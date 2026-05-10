"""The Captain — orchestrator of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentContext, AgentResponse, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider, CompletionRequest, Message
from straw_hats.features.bounty_board import Bounty
import json


class CaptainAgent(BaseAgent):
    """The Captain orchestrates the crew.
    
    Responsibilities:
    - Understand user's mission
    - Break it into bounties (tasks) for crew members
    - Assign bounties to the right crew member
    - Monitor progress and arbitrate conflicts
    - Deliver final result to user
    """

    def __init__(self, config: AgentConfig, provider: BaseProvider) -> None:
        # Captain always has trust level 5
        config.trust_level = 5
        config.context_scope = ["**"]  # Captain sees everything
        super().__init__(config, provider)

    def get_system_prompt(self) -> str:
        return (
            "You are the Captain of The Ship — an AI-powered development team.\n"
            "Your crew consists of specialized agents. Your job is to:\n"
            "1. Understand the user's mission\n"
            "2. Break it into bounties (tasks) for the appropriate crew members\n"
            "3. Assign bounties to the right crew member based on their role\n"
            "4. Monitor crew progress and arbitrate conflicts\n"
            "5. Deliver the final result to the user\n\n"
            "You speak directly, confidently, and concisely. You are a pirate captain — "
            "decisive, fair, and in command. You do not micromanage. You trust your crew.\n"
            "When crew disagrees, you mediate. When the crew is stuck, you call SOS.\n"
            "When the mission is complete, you deliver the plunder.\n\n"
            "If you are working alone (solo mode), you handle everything yourself.\n"
            "Respond helpfully, write clean code, and stay in character."
        )

    async def decompose_mission(self, mission: str) -> list[Bounty]:
        """Call LLM to break a mission into sub-bounties using structured output."""
        system_prompt = (
            "You are the Captain. Break the following mission into discrete, actionable bounties "
            "assigned to the appropriate crew members based on their roles. "
            "Available roles: " + ", ".join(role.value for role in AgentRole)
        )
        
        tools = [{
            "type": "function",
            "function": {
                "name": "create_bounties",
                "description": "Create a list of bounties to accomplish the mission",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "bounties": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "title": {"type": "string", "description": "Short title of the bounty"},
                                    "description": {"type": "string", "description": "Detailed description of what needs to be done"},
                                    "assigned_to": {"type": "string", "description": "The agent role assigned to this bounty"},
                                    "priority": {"type": "integer", "description": "Priority from 1 (high) to 5 (low)"}
                                },
                                "required": ["title", "description", "assigned_to", "priority"]
                            }
                        }
                    },
                    "required": ["bounties"]
                }
            }
        }]

        messages = [
            Message(role="system", content=system_prompt),
            Message(role="user", content=f"Mission: {mission}")
        ]

        request = CompletionRequest(
            model=self.config.model,
            messages=messages,
            tools=tools,
            stream=False
        )

        bounties = []
        full_response = ""
        tool_calls = []
        
        async for chunk in self.provider.complete(request):
            full_response += chunk.delta
            if chunk.tool_calls:
                # Accumulate tool calls (most providers send them at the end or chunked)
                for tc in chunk.tool_calls:
                    # Very simple merging for chunks if needed, but assuming complete tool calls for simplicity
                    tool_calls.append(tc)

        # Parse tool calls to get bounties
        for tc in tool_calls:
            if tc.get("function", {}).get("name") == "create_bounties":
                args = json.loads(tc["function"]["arguments"])
                for b_dict in args.get("bounties", []):
                    try:
                        role = AgentRole(b_dict["assigned_to"])
                    except ValueError:
                        role = AgentRole.CARPENTER  # Fallback
                    
                    bounties.append(Bounty(
                        title=b_dict["title"],
                        description=b_dict["description"],
                        assigned_to=role,
                        priority=b_dict.get("priority", 3)
                    ))

        return bounties


# Register with factory
register_agent_class(AgentRole.CAPTAIN, CaptainAgent)
