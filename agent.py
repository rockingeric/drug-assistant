"""Drug-info assistant: one agent, one retrieval tool, one guardrail.

Same OpenAI Agents SDK patterns as project_1: a @function_tool for retrieval,
an input guardrail with a cheap gate agent, and a Pydantic output model.
Run ingest.py first to build the Chroma store.
"""

import asyncio
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from pydantic import BaseModel
from agents import (
    Agent,
    GuardrailFunctionOutput,
    InputGuardrailTripwireTriggered,
    Runner,
    function_tool,
    gen_trace_id,
    input_guardrail,
    trace,
)

load_dotenv(override=True)

try:
    _collection = chromadb.PersistentClient(
        path=str(Path(__file__).parent / "chroma_db")
    ).get_collection("drug_monographs")
except Exception as e:
    raise SystemExit(
        f"Vector store not found ({e}). Run `uv run ingest.py` first."
    )


class Citation(BaseModel):
    drug: str
    section: str


class Answer(BaseModel):
    answer: str
    citations: list[Citation]
    refused: bool


@function_tool
def search_drug_info(query: str) -> str:
    """Search the drug monograph reference set. Returns the most relevant
    sections, each labelled with its drug and section name."""
    results = _collection.query(query_texts=[query], n_results=4)
    chunks = []
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        header = f"[drug: {meta['drug']} | section: {meta['section']}]"
        chunks.append(f"{header}\n{doc}")
    return "\n\n---\n\n".join(chunks)


class DosingCheck(BaseModel):
    is_patient_specific_dosing: bool
    reasoning: str


_gate = Agent(
    name="Dosing gate",
    instructions=(
        "Decide if the question asks for patient-specific dosing or "
        "treatment advice — a dose for a particular person or case ('my "
        "patient', 'a 6-year-old', 'someone on warfarin', 'should I take'). "
        "General questions about a drug's labelled dosage, interactions or "
        "side effects are NOT patient-specific."
    ),
    output_type=DosingCheck,
    model="gpt-4o-mini",
)


@input_guardrail
async def no_patient_dosing(ctx, agent, user_input) -> GuardrailFunctionOutput:
    result = await Runner.run(_gate, user_input, context=ctx.context)
    check = result.final_output
    return GuardrailFunctionOutput(
        output_info=check,
        tripwire_triggered=check.is_patient_specific_dosing,
    )


assistant = Agent(
    name="Drug Info Assistant",
    instructions=(
        "You answer questions about drugs for healthcare staff, using "
        "ONLY the search_drug_info tool. Rules:\n"
        "- Always search before answering; base the answer only on "
        "retrieved text.\n"
        "- Cite every claim: list each {drug, section} you relied on in "
        "citations.\n"
        "- If the retrieved text does not answer the question, say it is "
        "not found in the reference set, with no citations.\n"
        "- Never give patient-specific advice; describe only what the "
        "label says.\n"
        "- Set refused to false (the guardrail handles refusals)."
    ),
    tools=[search_drug_info],
    model="gpt-4o-mini",
    output_type=Answer,
    input_guardrails=[no_patient_dosing],
)

REFUSAL = Answer(
    answer=(
        "I can't advise on dosing for a specific patient. Please consult the "
        "prescriber or a clinical pharmacist. I can answer general questions "
        "about a drug's labelled dosage, interactions and adverse effects."
    ),
    citations=[],
    refused=True,
)


async def run(question):
    trace_id = gen_trace_id()
    with trace("Drug info", trace_id=trace_id):
        url = f"https://platform.openai.com/traces/trace?trace_id={trace_id}"
        print(f"View trace: {url}")
        try:
            result = await Runner.run(assistant, question)
            return result.final_output
        except InputGuardrailTripwireTriggered:
            return REFUSAL


if __name__ == "__main__":
    print(asyncio.run(run("Does Nulofen interact with warfarin?")))
