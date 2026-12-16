"""
LibreOffice MCP Extension - Registration Module

This module handles the registration and lifecycle of the LibreOffice MCP extension.
"""

import uno
import unohelper
import logging
import threading
import traceback
import sys
import os
from com.sun.star.lang import XServiceInfo
from com.sun.star.frame import XDispatchProvider, XDispatch
from com.sun.star.lang import XInitialization
from com.sun.star.task import XJobExecutor, XJob

# Add the pythonpath directory to sys.path for imports
_this_dir = os.path.dirname(__file__)
if _this_dir not in sys.path:
    sys.path.insert(0, _this_dir)

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("MCPExtension")

# Implementation name and service name for the extension
IMPLEMENTATION_NAME = "org.mcp.libreoffice.MCPExtension"
SERVICE_NAMES = ("com.sun.star.frame.ProtocolHandler",)

# Job that starts the server automatically when LibreOffice opens its first window
AUTOSTART_IMPLEMENTATION_NAME = "org.mcp.libreoffice.MCPAutoStart"
AUTOSTART_SERVICE_NAMES = ("com.sun.star.task.Job",)

SERVER_HOST = "localhost"
SERVER_PORT = 8765

# Global server state (shared across all handler instances)
_server_started = False
_ai_interface = None
_last_error = None
_lock = threading.Lock()


def _start_server():
    """Start the MCP HTTP server"""
    global _server_started, _ai_interface, _last_error

    with _lock:
        if _server_started:
            logger.info("Server already started")
            return

        try:
            logger.info("Starting MCP server...")

            # Import using absolute import (no relative imports in LO Python)
            import ai_interface

            _ai_interface = ai_interface.start_ai_interface(port=SERVER_PORT, host=SERVER_HOST)
            _server_started = True
            _last_error = None
            logger.info(f"MCP server started successfully on http://{SERVER_HOST}:{SERVER_PORT}")

        except Exception as e:
            _last_error = str(e)
            logger.error(f"Failed to start server: {e}")
            logger.error(traceback.format_exc())


def _stop_server():
    """Stop the MCP HTTP server"""
    global _server_started, _ai_interface

    with _lock:
        if not _server_started:
            logger.info("Server not running")
            return

        try:
            logger.info("Stopping MCP server...")
            import ai_interface
            ai_interface.stop_ai_interface()
            _ai_interface = None
            _server_started = False
            logger.info("MCP server stopped")

        except Exception as e:
            logger.error(f"Failed to stop server: {e}")
            logger.error(traceback.format_exc())


def _status_text():
    """Human-readable server status"""
    if _server_started:
        return f"MCP server is running on http://{SERVER_HOST}:{SERVER_PORT}"
    text = "MCP server is not running.\n\nStart it via MCP Server > Start MCP Server."
    if _last_error:
        text += f"\n\nLast start attempt failed:\n{_last_error}"
    return text


def _show_status(ctx):
    """Show the server status in a message box (falls back to the log)"""
    text = _status_text()
    logger.info(f"Server status: {text}")
    try:
        smgr = ctx.getServiceManager()
        desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        frame = desktop.getCurrentFrame()
        if frame is None:
            return
        window = frame.getContainerWindow()
        toolkit = window.getToolkit()
        from com.sun.star.awt.MessageBoxButtons import BUTTONS_OK
        box_type = uno.Enum("com.sun.star.awt.MessageBoxType", "INFOBOX")
        box = toolkit.createMessageBox(window, box_type, BUTTONS_OK, "MCP Server", text)
        box.execute()
        box.dispose()
    except Exception as e:
        logger.error(f"Could not show status dialog: {e}")


def _run_command(command, ctx):
    """Run a menu command (shared by dispatch() and trigger())"""
    if command == "start_mcp_server":
        # Run in thread to not block UI
        threading.Thread(target=_start_server, daemon=True).start()
    elif command == "stop_mcp_server":
        threading.Thread(target=_stop_server, daemon=True).start()
    elif command == "restart_mcp_server":
        def restart():
            _stop_server()
            _start_server()
        threading.Thread(target=restart, daemon=True).start()
    elif command == "get_status":
        # Runs on the UI thread, so a dialog is safe here
        _show_status(ctx)
    else:
        logger.warning(f"Unknown command: {command}")


class MCPProtocolHandler(unohelper.Base, XServiceInfo, XDispatchProvider, XDispatch, XInitialization, XJobExecutor):
    """Protocol handler for MCP extension menu commands"""

    def __init__(self, ctx):
        self.ctx = ctx
        self.frame = None
        logger.debug("MCPProtocolHandler created")

    # XInitialization
    def initialize(self, args):
        if args:
            self.frame = args[0]
        logger.debug("MCPProtocolHandler initialized with frame")

    # XServiceInfo
    def getImplementationName(self):
        return IMPLEMENTATION_NAME

    def supportsService(self, name):
        return name in SERVICE_NAMES

    def getSupportedServiceNames(self):
        return SERVICE_NAMES

    # XDispatchProvider
    def queryDispatch(self, url, target, flags):
        logger.debug(f"queryDispatch: {url.Complete}")
        if url.Protocol == "service:":
            return self
        return None

    def queryDispatches(self, requests):
        return tuple([self.queryDispatch(r.FeatureURL, r.FrameName, r.SearchFlags) for r in requests])

    # XDispatch
    def dispatch(self, url, args):
        logger.info(f"dispatch called: {url.Complete}")
        try:
            if "?" in url.Complete:
                command = url.Complete.split("?")[1]
                logger.info(f"Executing command: {command}")

                _run_command(command, self.ctx)

        except Exception as e:
            logger.error(f"Error in dispatch: {e}")
            logger.error(traceback.format_exc())

    # XJobExecutor - LibreOffice's built-in "service:" handler calls trigger()
    # instead of dispatch(), so menu commands arrive here.
    def trigger(self, args):
        logger.info(f"trigger called: {args}")
        command = args
        try:
            _run_command(command, self.ctx)
        except Exception as e:
            logger.error(f"Error in trigger: {e}")
            logger.error(traceback.format_exc())

    def addStatusListener(self, listener, url):
        pass

    def removeStatusListener(self, listener, url):
        pass


class MCPAutoStartJob(unohelper.Base, XServiceInfo, XJob):
    """Starts the MCP server when LibreOffice opens its first window.

    Registered for the onFirstVisibleTask event in Jobs.xcu. Set the
    environment variable LIBREOFFICE_MCP_NO_AUTOSTART=1 to disable it.
    """

    def __init__(self, ctx):
        self.ctx = ctx

    # XServiceInfo
    def getImplementationName(self):
        return AUTOSTART_IMPLEMENTATION_NAME

    def supportsService(self, name):
        return name in AUTOSTART_SERVICE_NAMES

    def getSupportedServiceNames(self):
        return AUTOSTART_SERVICE_NAMES

    # XJob
    def execute(self, args):
        if os.environ.get("LIBREOFFICE_MCP_NO_AUTOSTART", "").strip() not in ("", "0"):
            logger.info("Autostart disabled via LIBREOFFICE_MCP_NO_AUTOSTART")
            return None
        logger.info("Autostarting MCP server")
        threading.Thread(target=_start_server, daemon=True).start()
        return None


# Component factory - pass the class directly, not a function
g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    MCPProtocolHandler,
    IMPLEMENTATION_NAME,
    SERVICE_NAMES
)
g_ImplementationHelper.addImplementation(
    MCPAutoStartJob,
    AUTOSTART_IMPLEMENTATION_NAME,
    AUTOSTART_SERVICE_NAMES
)
