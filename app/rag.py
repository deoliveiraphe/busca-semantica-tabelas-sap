"""
rag.py — Local tiny LLM (RAG) engine using SmolLM.
Runs locally on CPU without extra costs.
"""
from __future__ import annotations

import logging

from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

logger = logging.getLogger(__name__)

_generator = None


def warmup() -> None:
    """Load the LLM into memory."""
    global _generator
    if _generator is not None:
        return

    logger.info("Loading LLM for RAG: HuggingFaceTB/SmolLM-135M-Instruct…")
    model_id = "HuggingFaceTB/SmolLM-135M-Instruct"
    
    try:
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForCausalLM.from_pretrained(model_id)
        _generator = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            device="cpu"
        )
        logger.info("LLM loaded OK")
    except Exception as e:
        logger.error("Failed to load LLM: %s", e)
        raise


def generate_answer(query: str, context: list[dict]) -> str:
    """Generate an answer using the LLM given the user query and the RAG context (table hits)."""
    global _generator
    if _generator is None:
        warmup()

    # Build context string
    context_str = "\n".join([
        f"- Tabela: {item['table']}, Campo: {item['field']}, Descrição: {item['description']}"
        for item in context
    ])
    
    prompt = (
        f"Abaixo estão os resultados semânticos encontrados nas tabelas do SAP "
        f"para a seguinte pergunta do usuário: '{query}'.\n\n"
        f"Contexto do SAP:\n{context_str}\n\n"
        f"Responda à pergunta do usuário de forma útil e em português. "
        f"Mencione as tabelas relevantes."
    )

    messages = [
        {
            "role": "system",
            "content": "Você é um consultor SAP amigável auxiliando com nomes de tabelas."
        },
        {
            "role": "user",
            "content": prompt
        }
    ]

    prompt_text = _generator.tokenizer.apply_chat_template(
        messages, 
        tokenize=False, 
        add_generation_prompt=True
    )

    docs = _generator(
        prompt_text,
        max_new_tokens=150,
        do_sample=True,
        temperature=0.3, 
        top_p=0.9,
        repetition_penalty=1.2,
        pad_token_id=_generator.tokenizer.eos_token_id
    )
    
    generated_text = docs[0]["generated_text"]
    # Slice after the last assistant turn
    if "<|im_start|>assistant" in generated_text:
        response = generated_text.split("<|im_start|>assistant")[-1].strip()
    else:
        response = generated_text[len(prompt_text):].strip()
    
    # Remove the end token if present
    response = response.replace("<|im_end|>", "").strip()
    return response


def generate_field_description(table_name: str, field_name: str, datatype: str) -> str:
    """Generate a short business-friendly description for one SAP field."""
    global _generator
    if _generator is None:
        warmup()

    prompt = (
        "Gere uma descricao curta (maximo 16 palavras), em portugues, "
        "para um campo tecnico SAP. Nao use markdown e nao invente regras de negocio.\n"
        f"Tabela: {table_name}\n"
        f"Campo: {field_name}\n"
        f"Tipo: {datatype or 'N/A'}\n"
    )

    messages = [
        {
            "role": "system",
            "content": "Voce explica campos SAP com foco em uso de negocio.",
        },
        {
            "role": "user",
            "content": prompt,
        },
    ]

    prompt_text = _generator.tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )

    docs = _generator(
        prompt_text,
        max_new_tokens=48,
        do_sample=False,
        repetition_penalty=1.05,
        pad_token_id=_generator.tokenizer.eos_token_id,
    )

    generated_text = docs[0]["generated_text"]
    if "<|im_start|>assistant" in generated_text:
        response = generated_text.split("<|im_start|>assistant")[-1].strip()
    else:
        response = generated_text[len(prompt_text):].strip()

    response = response.replace("<|im_end|>", " ").strip()
    response = " ".join(response.split())
    return response
