from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from graph.workflow import graph


def run_turn(text: str, user_id: str, config: RunnableConfig) -> None:
    result = graph.invoke({"messages": [HumanMessage(content=text)], "user_id": user_id}, config)
    while result.get("__interrupt__"):
        pending = result["__interrupt__"][0]
        action = pending.value
        print(f"\nAssistant: {action['question']}")
        approved = input("You (yes/no): ").strip().casefold() in {"yes", "y"}
        decision = {"approved": approved, "action": action["action"], "details": action["details"]}
        result = graph.invoke(Command(resume={pending.id: decision}), config)

    messages = result.get("messages", [])
    if messages and isinstance(messages[-1], AIMessage):
        print(f"Assistant: {messages[-1].text}")


def main() -> None:
    session_id = uuid4().hex
    user_id = f"terminal-{session_id}"
    config: RunnableConfig = {"configurable": {"thread_id": session_id}, "recursion_limit": 30}
    print("CineAgent terminal chat. Type /exit to quit.")
    try:
        while True:
            text = input("\nYou: ").strip()
            if text.lower() in {"/exit", "/quit"}:
                break
            if not text:
                continue
            try:
                run_turn(text, user_id, config)
            except GraphRecursionError:
                print("Assistant: I couldn’t finish that search. Which day or theatre would you like me to try?")
            except Exception:
                print("Assistant: Something went wrong. If you were booking or paying, ask me to check the status before trying again.")
    except (EOFError, KeyboardInterrupt):
        print()
    print("Goodbye.")


if __name__ == "__main__":
    main()
