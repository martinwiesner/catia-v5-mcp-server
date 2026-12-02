"""CATIA V5 MCP Server.

Main entry point. Exposes all CATIA V5 automation tools via the
Model Context Protocol (MCP) for use with Claude Desktop or Claude Code.

Usage:
    python -m catia_mcp.server
    # or
    catia-mcp  (if installed via pip)
"""

from __future__ import annotations

import asyncio
import logging
import os
import json
from jsonschema import validate
from jsonschema.exceptions import ValidationError
from catia_mcp.worker import STAWorker
from catia_mcp.reliability import CADFailure, envelope, context
from catia_mcp.tools.editing import EditingTools
from catia_mcp.tools.scripting import ScriptTools
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool, CallToolResult, ImageContent

from catia_mcp.connection import CATIAConnection
from catia_mcp.tools.assembly import AssemblyTools
from catia_mcp.tools.document import DocumentTools
from catia_mcp.tools.export import ExportTools
from catia_mcp.tools.gsd import GSDTools
from catia_mcp.tools.measurement import MeasurementTools
from catia_mcp.tools.part_design import PartDesignTools
from catia_mcp.tools.sketcher import SketcherTools

# ── Logging ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catia_mcp.log"),
            encoding="utf-8",
        ),
        logging.StreamHandler(sys.stderr),
    ],
)
logger = logging.getLogger("catia_mcp")


class CATIAMCPServer:
    """MCP Server that bridges Claude to CATIA V5 via COM Automation."""

    def __init__(self) -> None:
        self.server = Server("catia-v5-mcp")
        self.connection = CATIAConnection()
        self.worker = STAWorker()
        self._call_lock = asyncio.Lock()

        # Initialize tool modules with shared connection
        self.document_tools = DocumentTools(self.connection)
        self.sketcher_tools = SketcherTools(self.connection)
        self.part_design_tools = PartDesignTools(self.connection)
        self.gsd_tools = GSDTools(self.connection)
        self.assembly_tools = AssemblyTools(self.connection)
        self.measurement_tools = MeasurementTools(self.connection)
        self.export_tools = ExportTools(self.connection)

        # All tool modules
        self._tool_modules = [
            self.document_tools,
            self.sketcher_tools,
            self.part_design_tools,
            self.gsd_tools,
            self.assembly_tools,
            self.measurement_tools,
            self.export_tools,
            EditingTools(self.connection),
            ScriptTools(self.connection),
        ]

        # Build tool name -> module routing table
        self._tool_router: dict[str, Any] = {}
        for module in self._tool_modules:
            for tool_def in module.get_tool_definitions():
                self._tool_router[tool_def["name"]] = module

        self._setup_handlers()

    def _setup_handlers(self) -> None:
        """Register MCP protocol handlers."""

        @self.server.list_tools()
        async def handle_list_tools() -> list[Tool]:
            tools = []
            for module in self._tool_modules:
                for tool_def in module.get_tool_definitions():
                    tools.append(
                        Tool(
                            name=tool_def["name"],
                            description=tool_def["description"],
                            inputSchema=tool_def["inputSchema"],
                        )
                    )
            logger.info("Listed %d tools", len(tools))
            return tools

        @self.server.call_tool()
        async def handle_call_tool(
            name: str, arguments: dict[str, Any] | None
        ) -> CallToolResult:
            arguments = arguments or {}
            try:
                async with self._call_lock:
                    result = await self.worker.call(lambda: self._execute(name,arguments))
            except Exception as exc:
                result = envelope(name,error=exc)
            content=[TextContent(type='text',text=json.dumps(result,ensure_ascii=False,default=str))]
            if name=='catia_screenshot' and result['ok']:
                import base64
                path=result['data']['file_path']
                from PIL import Image
                import io
                try:
                    with Image.open(path) as img:
                        img.thumbnail((1600,1600))
                        out=io.BytesIO(); img.convert('RGB').save(out,format='PNG')
                    content.append(ImageContent(type='image',mimeType='image/png',data=base64.b64encode(out.getvalue()).decode()))
                except Exception as exc:
                    result['data']['preview_warning']=str(exc)
                    content=[TextContent(type='text',text=json.dumps(result,ensure_ascii=False,default=str))]
            return CallToolResult(content=content,structuredContent=result,isError=not result['ok'])

    def _execute(self,name,arguments):
        try:
            module=self._tool_router.get(name)
            if module is None: raise CADFailure('UNKNOWN_TOOL',name)
            definition=next(d for d in module.get_tool_definitions() if d['name']==name)
            validate(arguments,definition['inputSchema'])
            sketch_safe = name.startswith(('catia_sketch_', 'catia_get_', 'catia_list_')) or name in ('catia_close_sketch','catia_edit_sketch','catia_create_sketch','catia_screenshot','catia_fit_all','catia_set_view')
            if self.connection.editing_sketch is not None and not sketch_safe:
                raise CADFailure('SKETCH_OPEN','Close the sketch before changing other model objects.')
            if name not in ('catia_connect','catia_disconnect'):
                self.connection.ensure_connected()
            data=module.execute(name,arguments)
            if isinstance(data,str):
                try: data=json.loads(data)
                except ValueError:
                    if data.lower().startswith(('error','failed')):
                        raise CADFailure('OPERATION_FAILED',data)
                    data={'message':data,'geometry_effect_verified':False}
            result=envelope(name,data=data)
            result['context']=context(self.connection) if name!='catia_disconnect' else {}
            logger.info('RESULT %s',json.dumps(result,ensure_ascii=False,default=str))
            return result
        except Exception as exc:
            if isinstance(exc,(ValueError,ValidationError)) and not isinstance(exc,CADFailure):
                exc=CADFailure('INVALID_ARGUMENT',str(exc))
            result=envelope(name,error=exc)
            # Capture diagnostics on the same COM worker, never on the transport thread.
            if self.connection.app is not None: result['context']=context(self.connection)
            result['recovery']={'rollback_supported':False,'next_action':'Inspect named objects before retrying; partial changes may remain.'}
            logger.error('RESULT %s',json.dumps(result,ensure_ascii=False,default=str))
            return result

    async def run(self) -> None:
        """Run the MCP server over stdio."""
        logger.info("Starting CATIA V5 MCP Server...")
        logger.info("Registered %d tools across %d modules",
                     len(self._tool_router), len(self._tool_modules))

        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                self.server.create_initialization_options(),
            )


def main() -> None:
    """Entry point for the CATIA V5 MCP Server."""
    server = CATIAMCPServer()
    try:
        asyncio.run(server.run())
    finally:
        server.worker.close()


if __name__ == "__main__":
    main()
