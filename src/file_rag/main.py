import asyncio
# pragma: no cover  MC8yOmFIVnBZMlhwdTRUbGphRG1zWjg2ZEd4TlNRPT06Y2JmZjQ2ODI=

from file_rag.engines.file_chat_engine import FileChatEngineFactory
engine = asyncio.run(FileChatEngineFactory.create_engine())
# pylint: disable  MS8yOmFIVnBZMlhwdTRUbGphRG1zWjg2ZEd4TlNRPT06Y2JmZjQ2ODI=

graph = engine.graph