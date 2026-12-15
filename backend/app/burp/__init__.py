"""Burp, reached through our own extension or, without it, the official one."""

from app.burp.extension import ExtensionClient
from app.burp.history import BurpUnreachable
from app.burp.mcp import McpClient
from app.core.config import settings


class Burp:
    def __init__(self, extension: ExtensionClient, mcp: McpClient) -> None:
        self.extension = extension
        self.mcp = mcp

    def connect(self) -> ExtensionClient | McpClient:
        """The source to read from. Never opens an approval dialog in Burp."""
        try:
            self.extension.check()
        except BurpUnreachable:
            pass
        else:
            return self.extension
        try:
            self.mcp.check()
        except BurpUnreachable as error:
            raise BurpUnreachable(
                "Burp is not reachable. Start Burp and check that the HackBot "
                "Bridge extension is loaded."
            ) from error
        return self.mcp


def get_burp() -> Burp:
    return Burp(
        extension=ExtensionClient(settings.BURP_EXTENSION_URL),
        mcp=McpClient(settings.BURP_MCP_URL),
    )
