# Existing Konkani datasets (Hugging Face and Kaggle)

Snapshot of 2026-12-21, made by `scrapers/external_datasets.py`. Script shares are a rough sample of each dataset's text (Kannada / Devanagari / Latin letters); zip files and gated sets are not sampled.

**Finding:** almost no existing dataset has Kannada-script Konkani. The only ones with a real share are synthetic or small: `konkani/konkani-instruct-100k`, `konkani/konkani-bench` and two transliteration sets. Existing parallel data is Goan Konkani in Devanagari or Roman script.

| Kind | Dataset | Size (MB) | Kannada | Devanagari | Latin | Licence | Status |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| parallel | [konkani/english-konkani](https://huggingface.co/datasets/konkani/english-konkani) (hf) | 9.0 | 0% | 0% | 100% | mit | ok |
| parallel | [shrusti333/konkani_translation](https://huggingface.co/datasets/shrusti333/konkani_translation) (hf) | 2.6 | 0% | 57% | 43% | not stated | ok |
| parallel | [konkani/Konkani_New_testament_bible](https://huggingface.co/datasets/konkani/Konkani_New_testament_bible) (hf) | 2.0 | 0% | 0% | 99% | not stated | ok |
| parallel | [google/smol](https://huggingface.co/datasets/google/smol) (hf) | 1.0 | 0% | 0% | 100% | cc-by-4.0 | ok |
| parallel | [predictionguard/english-hindi-marathi-konkani-corpus](https://huggingface.co/datasets/predictionguard/english-hindi-marathi-konkani-corpus) (hf) | 0.7 | 0% | 100% | 0% | not stated | ok |
| parallel | [SunayanaGawde/admin-test-en-mr-kon-parallel-500-sentences](https://huggingface.co/datasets/SunayanaGawde/admin-test-en-mr-kon-parallel-500-sentences) (hf) | 0.3 | 0% | 66% | 34% | apache-2.0 | ok |
| parallel | [ai4bharat/BPCC](https://huggingface.co/datasets/ai4bharat/BPCC) (hf) |  |  |  |  | not stated | gated: needs HF_TOKEN |
| parallel | [siddhiraney/english-konkani-dataset-v1](https://www.kaggle.com/datasets/siddhiraney/english-konkani-dataset-v1) (kaggle) | 0.0 | 0% | 50% | 50% | Other (specified in description) | ok |
| benchmark | [deepmind/indic-gen-bench](https://www.kaggle.com/datasets/deepmind/indic-gen-bench) (kaggle) | 326.7 | 0% | 1% | 97% | Other (specified in description) | ok |
| benchmark | [konkani/konkani-bench](https://huggingface.co/datasets/konkani/konkani-bench) (hf) | 0.1 | 24% | 21% | 55% | mit | ok |
| benchmark | [facebook/bouquet](https://huggingface.co/datasets/facebook/bouquet) (hf) |  |  |  |  | cc-by-4.0 | gated: needs HF_TOKEN |
| benchmark | [ai4bharat/IN22-Gen](https://huggingface.co/datasets/ai4bharat/IN22-Gen) (hf) |  |  |  |  | cc-by-4.0 | gated: needs HF_TOKEN |
| benchmark | [ai4bharat/IN22-Conv](https://huggingface.co/datasets/ai4bharat/IN22-Conv) (hf) |  |  |  |  | cc-by-4.0 | gated: needs HF_TOKEN |
| benchmark | [openlanguagedata/flores_plus](https://huggingface.co/datasets/openlanguagedata/flores_plus) (hf) |  |  |  |  | cc-by-sa-4.0 | gated: needs HF_TOKEN |
| instruct | [konkani/konkani-instruct-100k](https://huggingface.co/datasets/konkani/konkani-instruct-100k) (hf) | 445.0 | 17% | 7% | 77% | cc-by-4.0 | ok |
| transliteration | [Reubencf/adaption-konkani-triscript-instruct](https://huggingface.co/datasets/Reubencf/adaption-konkani-triscript-instruct) (hf) | 25.8 | 7% | 7% | 85% | not stated | ok |
| transliteration | [ai4bharat/Aksharantar](https://huggingface.co/datasets/ai4bharat/Aksharantar) (hf) | 17.4 | 0% | 0% | 0% | cc | ok |
| transliteration | [rodriguescarson/adaption-konkani-script-12k](https://huggingface.co/datasets/rodriguescarson/adaption-konkani-script-12k) (hf) | 2.5 | 14% | 28% | 57% | cc-by-nc-4.0 | ok |
| monolingual | [Reubencf/konkani-newspapers](https://huggingface.co/datasets/Reubencf/konkani-newspapers) (hf) | 4333.7 | 0% | 0% | 100% | unknown | ok |
| monolingual | [praveenkumar99/Konkani_Raw](https://huggingface.co/datasets/praveenkumar99/Konkani_Raw) (hf) | 1269.1 | 0% | 61% | 39% | not stated | ok |
| monolingual | [omdeep22/Konkani_books_corpus-v2](https://huggingface.co/datasets/omdeep22/Konkani_books_corpus-v2) (hf) | 1022.4 | 0% | 100% | 0% | mit | ok |
| monolingual | [nischaymandrekar/konkani-cpt-raw-dataset](https://www.kaggle.com/datasets/nischaymandrekar/konkani-cpt-raw-dataset) (kaggle) | 847.5 | 0% | 99% | 1% | Unknown | ok |
| monolingual | [domnicfernandes08/konkani-dataset](https://www.kaggle.com/datasets/domnicfernandes08/konkani-dataset) (kaggle) | 208.6 | 0% | 29% | 71% | Unknown | ok |
| monolingual | [snjeev/konkani-agricultural-domain-corpus](https://www.kaggle.com/datasets/snjeev/konkani-agricultural-domain-corpus) (kaggle) | 139.9 | 0% | 51% | 49% | MIT | ok |
| monolingual | [adrianjfernandes/konkanimerged](https://www.kaggle.com/datasets/adrianjfernandes/konkanimerged) (kaggle) | 49.1 | 0% | 39% | 61% | Unknown | ok |
| monolingual | [mansiaggarwal88/indian-language-wikipedia-corpus-20-languages](https://www.kaggle.com/datasets/mansiaggarwal88/indian-language-wikipedia-corpus-20-languages) (kaggle) | 36.6 | 0% | 1% | 32% | CC BY-SA 4.0 | ok |
| monolingual | [shaileshvelip/webscrapdata](https://www.kaggle.com/datasets/shaileshvelip/webscrapdata) (kaggle) | 32.6 | 0% | 0% | 100% | Unknown | ok |
| monolingual | [ai4bharat/sangraha](https://huggingface.co/datasets/ai4bharat/sangraha) (hf) | 32.5 | 0% | 13% | 86% | cc-by-4.0 | ok |
| monolingual | [adrianjfernandes/dataset-2](https://www.kaggle.com/datasets/adrianjfernandes/dataset-2) (kaggle) | 25.6 | 0% | 0% | 0% | not stated | ok |
| monolingual | [HuggingFaceFW/fineweb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2) (hf) | 16.9 | 0% | 48% | 52% | odc-by | ok |
| monolingual | [anag007/asmitai_wiki_konkani_dataset](https://huggingface.co/datasets/anag007/asmitai_wiki_konkani_dataset) (hf) | 11.3 | 0% | 23% | 77% | apache-2.0 | ok |
| monolingual | [wikimedia/wikipedia](https://huggingface.co/datasets/wikimedia/wikipedia) (hf) | 11.3 | 0% | 0% | 100% | cc-by-sa-3.0, gfdl | ok |
| monolingual | [cis-lmu/GlotCC-V1](https://huggingface.co/datasets/cis-lmu/GlotCC-V1) (hf) | 4.6 | 0% | 51% | 49% | cc0-1.0 | ok |
| monolingual | [konkani/Goan_Data](https://huggingface.co/datasets/konkani/Goan_Data) (hf) | 3.4 | 0% | 0% | 100% | mit | ok |
| monolingual | [uonlp/CulturaX](https://huggingface.co/datasets/uonlp/CulturaX) (hf) |  |  |  |  | not stated | gated: needs HF_TOKEN |
| ocr | [cfilt/RoundTripOCR-konkani](https://huggingface.co/datasets/cfilt/RoundTripOCR-konkani) (hf) | 1007.9 | 0% | 93% | 7% | apache-2.0 | ok |
| language-id | [processvenue/indian-language-identification](https://www.kaggle.com/datasets/processvenue/indian-language-identification) (kaggle) | 36.5 | 2% | 44% | 18% | CC BY-SA 4.0 | ok |
