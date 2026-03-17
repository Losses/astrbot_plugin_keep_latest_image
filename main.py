import json

from astrbot.api import logger
from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.provider import LLMResponse, ProviderRequest
from astrbot.api.star import Context, Star, register


@register(
    "StripHistoryImages",
    "your-name-or-id",
    "Strips stale tool-generated images (e.g. screenshots) from LLM context to prevent context window bloat.",
    "2.0.0",
)
class StripHistoryImages(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        logger.info("[StripHistoryImages] Initialized v2.0.0")

    @staticmethod
    def _strip_all_images(messages: list) -> int:
        """Replace every image_url part in *messages* with a text placeholder.

        User-uploaded images are already converted to <image_caption> text by
        AstrBot before reaching the hooks, so every image_url remaining in
        contexts/history is a tool-injected screenshot.

        Operates in-place.  Returns the number of images stripped.
        """
        stripped = 0
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            new_content = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    new_content.append(
                        {"type": "text", "text": "[image stripped by StripHistoryImages]"}
                    )
                    stripped += 1
                else:
                    new_content.append(part)
            msg["content"] = new_content
        return stripped

    @filter.on_llm_request()
    async def strip_on_request(
        self, event: AstrMessageEvent, req: ProviderRequest
    ) -> None:
        """Pre-loop: strip all historical images so the agent loop starts
        with zero images.  If the agent needs a screenshot it will capture
        a fresh one during the tool loop."""
        try:
            if not req.contexts:
                return
            stripped = self._strip_all_images(req.contexts)
            if stripped:
                logger.info("[StripHistoryImages] on_llm_request: stripped %d image(s)", stripped)
        except Exception as e:
            logger.error("[StripHistoryImages] on_llm_request error: %s", e, exc_info=True)

    @filter.on_llm_response()
    async def strip_on_response(
        self, event: AstrMessageEvent, resp: LLMResponse
    ) -> None:
        """Post-loop: strip images from persisted conversation history.

        This hook runs before ``record_llm_resp_to_ltm``, so it cleans up
        images from *previous* turns that are already in the DB.  The current
        turn's images (written by ``record_llm_resp_to_ltm`` after this hook)
        will be cleaned by ``strip_on_request`` at the start of the next turn.
        """
        try:
            uid = event.unified_msg_origin
            conv_mgr = self.context.conversation_manager
            curr_cid = await conv_mgr.get_curr_conversation_id(uid)
            if not curr_cid:
                return

            conversation = await conv_mgr.get_conversation(uid, curr_cid)
            if not conversation or not conversation.history:
                return

            history = (
                json.loads(conversation.history)
                if isinstance(conversation.history, str)
                else conversation.history
            )
            stripped = self._strip_all_images(history)
            if stripped:
                await conv_mgr.update_conversation(uid, curr_cid, history=history)
                logger.info(
                    "[StripHistoryImages] on_llm_response: stripped %d image(s), persisted",
                    stripped,
                )
        except Exception as e:
            logger.error("[StripHistoryImages] on_llm_response error: %s", e, exc_info=True)
            