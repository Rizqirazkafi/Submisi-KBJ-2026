# General Information

## Author Information
Full name: Faradiba Annisa
NRP: 6025261019

## Project Title
JSON-RPC MCP Message Artifacts on NT Heap Windows

## Abstract
AI agents can use Model Context Protocol (MCP) to connect with external tools. However, an AI agent can also be abused by threat actors, and its logs may not be available after an attack. Volatile memory can be another source of evidence, but MCP artifacts in Windows memory have not been studied yet. This work searches MCP messages in the NT heap of Windows. The experiment uses Codex CLI as the MCP client, with Context7 as the stdio server and DeepWiki as the HTTP server, running on a Windows 11 virtual machine. A Volatility 3 plugin is developed based on HeapList to find related processes, read their heap entries, and carve JSON-RPC messages. The results show that MCP messages such as initialize, tool listing, and tool calling messages can be found in the heap of both client and server processes. However, most of them are partial, and only a few messages are complete. The found messages still contain useful information for investigation, such as tool names, arguments, session metadata, and a fragment of an access token.

## Keywords
_Memory forensics, digital forensics MCP, JSON-RPC, NT heap, Windows memory_

## License Scope
The project source code is licensed under the GNU General Public License version 3.

## Source Code
The project source code coulde be found at https://github.com/faradibaa/mcpheap.