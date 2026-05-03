"""The Captain — orchestrator of The Ship's crew."""
from __future__ import annotations
from straw_hats.core.agent import BaseAgent, AgentConfig, AgentContext, AgentResponse, AgentRole
from straw_hats.core.agent_factory import register_agent_class
from straw_hats.providers.base import BaseProvider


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


# Register with factory
register_agent_class(AgentRole.CAPTAIN, CaptainAgent)
