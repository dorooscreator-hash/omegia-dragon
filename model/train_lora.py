"""QLoRA Fine-Tuning starter script for Omegia Dragon (اومجيا دراجون).

Run on a GPU machine (or free Google Colab T4 GPU):
  pip install torch transformers datasets peft trl bitsandbytes accelerate
  python model/train_lora.py
"""

from __future__ import annotations

import json
from pathlib import Path

BASE_MODEL = "Qwen/Qwen2.5-Coder-7B-Instruct"
DATASET_PATH = Path(__file__).parent / "dataset_sample.jsonl"
OUTPUT_DIR = Path(__file__).parent / "omegia-dragon-lora"


def load_examples(path: Path) -> list[dict[str, str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def main() -> None:
    try:
        import torch
        from datasets import Dataset
        from peft import LoraConfig, get_peft_model
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
            TrainingArguments,
            Trainer,
        )
    except ImportError as exc:
        print(
            "محتاج تثبت مكتبات التدريب الأول على جهاز فيه كارت شاشة (GPU) أو Google Colab:\n"
            "pip install torch transformers datasets peft accelerate bitsandbytes\n"
            f"(المكتبة الناقصة: {exc})"
        )
        return

    raw_rows = load_examples(DATASET_PATH)
    texts = [
        f"<|im_start|>system\nأنت اومجيا دراجون، الوكيل الذكي لشركة OMEGIA.<|im_end|>\n"
        f"<|im_start|>user\n{r['instruction']}<|im_end|>\n"
        f"<|im_start|>assistant\n{r['response']}<|im_end|>"
        for r in raw_rows
    ]

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    tokenizer.pad_token = tokenizer.eos_token

    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL,
        quantization_config=bnb_config,
        device_map="auto",
    )

    lora_config = LoraConfig(
        r=16,
        lora_alpha=32,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
        lora_dropout=0.05,
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora_config)

    ds = Dataset.from_dict({"text": texts})

    def tokenize(batch):
        tokens = tokenizer(batch["text"], truncation=True, max_length=1024, padding="max_length")
        tokens["labels"] = tokens["input_ids"].copy()
        return tokens

    tokenized = ds.map(tokenize, batched=True, remove_columns=["text"])

    args = TrainingArguments(
        output_dir=str(OUTPUT_DIR),
        num_train_epochs=3,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        fp16=True,
        logging_steps=1,
        save_strategy="epoch",
    )

    trainer = Trainer(model=model, args=args, train_dataset=tokenized)
    trainer.train()
    model.save_pretrained(str(OUTPUT_DIR))
    tokenizer.save_pretrained(str(OUTPUT_DIR))
    print(f"✅ تم حفظ تدريب اومجيا دراجون بنجاح في: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
