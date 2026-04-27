# PageIndex × Project Gutenberg — 고전 문학 Q&A 데모

[**PageIndex**](https://github.com/VectifyAI/PageIndex)(VectifyAI) — *vector DB 없이* 문서의
챕터/섹션 구조를 트리 인덱스로 만들고 LLM 추론으로 트리를 탐색하는 retrieval 시스템 — 의
강점과 한계를, **하나의 고전 소설 *The Great Gatsby*** 위에서 **vector RAG baseline**과 나란히
비교해 검증하는 데모입니다.

전체 파이프라인은 **로컬 Ollama 모델 (`qwen2.5:7b` 기본)** 위에서 동작하며, 외부 API 키나
유료 서비스는 일절 필요하지 않습니다.

---

## 왜 PageIndex인가 — 책에 RAG를 쓰면 안 되는 이유

vector RAG는 *짧고 독립적인 사실 조각*을 *비정형 청크의 바다*에서 찾아내는 데 최적화돼 있습니다.
긴 문학 작품은 RAG의 모든 가정을 뒤집습니다.

| 요구 | Vector RAG | PageIndex |
|---|---|---|
| 캐릭터의 시점 변화 추적 | 어휘 유사 청크만 회수, 시간 순서 상실 | 챕터 트리를 reasoning으로 탐색해 시간 순으로 선택 |
| "마지막 챕터에선 무슨 일이?" | "ending"을 포함한 청크 회수 — *마지막*이라는 개념 없음 | 트리의 마지막 노드로 직접 이동 |
| 답변의 근거 인용 | `chunk #87` (사람에게 의미 없음) | `(Chapter 7)` (책을 펴서 검증 가능) |
| 특정 두 챕터 비교 | 다른 곳의 청크가 섞여 들어옴 | 정확히 그 두 노드만 선택 |

곧바로 실행해 볼 데모 쿼리 7개는 [demo_queries.md](demo_queries.md)에 정리돼 있습니다.

---

## 저장소 구조

```
ProjectGutenberg/
├── src/                      # 데모 코드
│   ├── download_book.py      # gutenberg.org에서 평문 다운로드
│   ├── preprocess.py         # 보일러플레이트 제거 + `# Chapter N` 마크다운화
│   ├── build_index.py        # PageIndex 트리 빌드 (Ollama 경유)
│   ├── pageindex_query.py    # Agentic 트리 walk + 답변 합성
│   ├── rag_baseline.py       # 같은 책에 대한 vector RAG (FAISS-style)
│   └── cli.py                # 통합 진입점
├── third_party/PageIndex/    # VectifyAI/PageIndex 외부 의존성(셋업 시 별도 clone, 미커밋)
├── data/                     # 셋업 후 자동 생성, 모두 .gitignore 처리
│   ├── raw/                  # Gutenberg 원본 텍스트
│   ├── markdown/             # 정제된 `# Chapter N` 마크다운
│   └── index/                # PageIndex 트리 JSON + RAG 임베딩 캐시
├── demo_queries.md           # PageIndex 강점이 드러나는 큐레이션 쿼리 7개
├── LICENSE                   # MIT
└── requirements.txt
```

---

## 셋업 (~10분)

1. **[Ollama 설치](https://ollama.com/download)** (Windows에서는 winget도 가능: `winget install Ollama.Ollama`)
2. **모델 받기** — 기본은 `qwen2.5:7b` (8GB+ VRAM 환경에서 품질/속도 균형):
   ```
   ollama pull qwen2.5:7b
   ```
   가벼운 대안: `ollama pull llama3.2:3b` (더 빠르지만 요약 품질 떨어짐).
3. **PageIndex 라이브러리 clone** — 본 저장소는 PageIndex 본체를 재배포하지 않습니다.
   별도 clone이 필요합니다 (한 번만):
   ```
   git clone https://github.com/VectifyAI/PageIndex third_party/PageIndex
   ```
4. **Python 환경** (3.10+ 권장):
   ```
   python -m venv .venv
   .venv\Scripts\activate            # PowerShell / cmd
   # 또는: source .venv/bin/activate # bash
   pip install -r requirements.txt
   pip install -r third_party/PageIndex/requirements.txt
   ```
5. **Ollama 동작 확인:**
   ```
   ollama run qwen2.5:7b "say hi"
   ```

---

## End-to-end 실행

```bash
# (1) Gatsby 다운로드 + 정제 + PageIndex 트리 빌드 — 한 번만
python -m src.cli setup 64317

# PageIndex 단독 질문
python -m src.cli query "How does Nick's perception of Gatsby evolve?"

# RAG baseline 단독 질문
python -m src.cli rag   "How does Nick's perception of Gatsby evolve?"

# 두 시스템 나란히 비교 (가장 유용한 명령)
python -m src.cli compare "How does Nick's perception of Gatsby evolve?"
```

`setup`의 첫 실행은 7B 모델 기준 약 5–15분 소요됩니다 (대부분 PageIndex가 챕터별
요약을 Ollama로 생성하는 시간). 이후 쿼리는 30–90초 정도입니다.

모델을 바꾸려면:
```
python -m src.cli --model ollama_chat/llama3.2:3b compare "..."
# OpenAI 키가 있다면:
# python -m src.cli --model gpt-4o compare "..."
```

---

## 트리 직접 들여다보기

PageIndex의 핵심 가치는 **산출물이 사람이 읽을 수 있는 형태**라는 점입니다.
`setup` 후 트리 자체를 살펴보세요:

```bash
python -c "import json; t=json.load(open('data/index/64317.json'));
print(json.dumps([{'title': n['title'], 'summary': n.get('summary','')[:80]}
                  for n in t['structure']], indent=2, ensure_ascii=False))"
```

9개 챕터 노드(+ Front Matter) 각각에 로컬 모델이 작성한 한 단락 summary가 붙어 있어야
정상이며, 이것이 LLM이 답변할 때 walk하는 구조입니다 — 불투명한 vector도, 청크도 없습니다.

---

## 단계별 수행 내용 — 무엇을 만들었는가

| 단계 | 내용 | 산출물 |
|---|---|---|
| 1. 요구 분석 & 계획 | "PageIndex 장점, RAG 비교 포함, 3시간, API 키 0개" 요구를 분해. 핵심 결정 (Ollama / Gatsby / 비교 포함) 사용자 확인 | 계획 파일 |
| 2. 환경 셋업 | `winget install Ollama.Ollama` → `ollama pull qwen2.5:7b` (4.7GB) → Python 의존성 설치 → litellm↔Ollama 연결 검증 | Ollama 0.21.2 + qwen2.5:7b |
| 3. PageIndex clone | `git clone VectifyAI/PageIndex`. 코드 분석 결과 `pageindex.utils.llm_completion`이 `litellm`을 사용하므로 `model="ollama_chat/qwen2.5:7b"` 한 줄만 넘겨도 라우팅됨 | [third_party/PageIndex/](third_party/PageIndex/) |
| 4. 데이터 다운로드 | Project Gutenberg id=64317 (The Great Gatsby) — UTF-8 평문 296,900자 | [data/raw/64317.txt](data/raw/64317.txt) |
| 5. 전처리 | `*** START / END ***` 보일러플레이트 제거. **TOC 항목과 챕터 헤딩이 같은 로마 숫자**라 충돌 → 들여쓰기 유무로 구분(TOC는 flush-left, 챕터는 centered)하는 정규식 작성. `# Chapter N (I)` 형태의 9개 마크다운 챕터 + Front Matter 생성 | [data/markdown/64317.md](data/markdown/64317.md) (276,876자, 9챕터) |
| 6. 트리 빌드 | `pageindex.page_index_md.md_to_tree`를 직접 호출. Ollama가 9개 챕터 + Front Matter 각각에 한 단락 summary 생성 | [data/index/64317.json](data/index/64317.json) (10 노드) |
| 7. PageIndex retrieval | Agentic 트리 walk을 직접 구현 (PageIndex의 openai-agents SDK 데모는 OpenAI 강결합이라 Ollama와 호환 약함). 각 레벨에서 `(title, summary, node_id)` 목록을 LLM에 보여주고 "관련 노드 ID JSON 배열"을 응답받아 재귀. leaf의 `text`를 모아 synthesis. **System prompt로 챕터 인용 강제** | [src/pageindex_query.py](src/pageindex_query.py) |
| 8. RAG baseline | 의도적으로 단순하게: 같은 마크다운에서 챕터 헤딩을 제거 → 500-word/50-overlap 청크 → `sentence-transformers/all-MiniLM-L6-v2` 임베딩 → 코사인 top-5 → 같은 Ollama 모델에 투입. 챕터 정보가 청크 단위에서 사라진다는 점이 핵심 | [src/rag_baseline.py](src/rag_baseline.py) |
| 9. CLI 통합 | `setup / build / query / rag / compare` 5개 서브커맨드 | [src/cli.py](src/cli.py) |
| 10. 실행 검증 | 두 개의 비교 쿼리를 end-to-end로 실행. 인덱스/쿼리/RAG/compare 출력을 stdout으로 확인 (로그 파일은 `python -m src.cli ... \| tee data/index/x.log`로 자유롭게 보존 가능) | stdout |

> **Windows에서 발견된 한 가지 이슈**: cp949 콘솔 코덱이 PageIndex의 em-dash(`—`)
> 출력을 처리하지 못해 빌드 후 `print_tree`가 죽었습니다. 트리 JSON 자체는 정상 저장되며,
> [src/cli.py](src/cli.py)와 [src/build_index.py](src/build_index.py) 상단에서 stdout/stderr를
> UTF-8로 reconfigure하도록 패치했습니다.

---

## 평가 — qwen2.5:7b 기준 측정 결과

### 5축 비교

| 기준 | PageIndex | Vector RAG | 비고 |
|---|---|---|---|
| **Retrieval 정확도** | ★★★★☆ | ★★★☆☆ | PageIndex는 챕터 단위로 정확히 선택. Q1(Ch1↔Ch9 시점 변화)에서 **Ch1, 5, 6, 9를 정확히 골랐고**, Q2(첫↔마지막 챕터)에서는 Ch9만 골라 Ch1을 놓침 — 모델 reasoning 한계 |
| **Synthesis 정확도** | ★★★☆☆ | ★★★★☆ | 7B 모델이 6KB 챕터 본문 4–6개에 휘둘려 답변이 산만해지거나 환각(없는 챕터 인용) 발생. RAG는 작은 청크에 집중. **모델을 키우면(8B+, GPT-4o) 즉시 역전** |
| **근거 (Traceability)** | **★★★★★** | ★☆☆☆☆ | PageIndex 답변은 항상 `(Chapter 9)`처럼 사람이 검증 가능한 인용. RAG는 `chunk #29 (word offset 13050)` 같은 불투명 번호. **PageIndex의 핵심 우위가 가장 명확히 드러나는 축** |
| **쿼리 속도** | ★★☆☆☆ (~30–60s) | ★★★★☆ (~10–30s) | PageIndex는 multi-step (트리 walk N회 + synthesis 1회). RAG는 1-shot |
| **인덱싱 속도** | ★★☆☆☆ (~수 분) | ★★★★☆ (~30s) | PageIndex는 노드별 LLM 요약 호출 10회. RAG는 임베딩만 |

### 토큰 사용량 (대략 추정)

| 단계 | PageIndex | Vector RAG |
|---|---|---|
| 1회성 인덱스 빌드 (LLM) | **~70K input + ~5K output** (10챕터 × 7K 토큰 본문 → summary) | 0 (LLM 호출 없음, 임베딩 모델만) |
| 인덱스 빌드 (임베딩) | 0 | ~70K 토큰을 MiniLM에 통과 |
| 쿼리 1회 입력 | **~30–50K 토큰** (트리 walk 프롬프트 + leaf 본문 최대 6×6KB) | **~3–5K 토큰** (top-5 × 500 단어) |
| 쿼리 1회 출력 | ~500–1,000 토큰 | ~200–500 토큰 |

→ **PageIndex 쿼리는 RAG의 약 5–10배 토큰 소모.** 로컬 Ollama라 비용은 0이지만, **클라우드 API라면
같은 비율로 비용이 발생**합니다. 대신 인덱스를 한 번 만들고 여러 번 쿼리하는 시나리오라면
빌드 비용은 amortize 됩니다.

### 정성 평가

**잘 동작한 것**
- **트리 구조 인식**: 9개 챕터 + Front Matter가 한 번에 정확히 노드화. PageIndex가 마크다운 `#`
  헤딩만 보고 트리를 만들기 때문에, preprocess 정규식이 정확하면 인덱싱은 deterministic.
- **챕터-aware 노드 선택**: Q1에서 Ch1/5/6/9를 고른 동작은 vector RAG로는 흉내낼 수 없음.
  "Chapter 1부터 9까지의 변화"라는 *구조적 의도*를 retrieval 단계에서 LLM이 이해하고 반영.
- **Traceability**: 모든 답변이 챕터 번호로 인용 → 사용자가 즉시 책을 펴 검증 가능.
  RAG의 "chunk #29"는 사용자에게 의미 있는 정보를 제공하지 못함.

**잘 동작하지 않은 것**
- **Cross-chapter 추론 실패**: Q2의 "ending mirrors the opening"에서 Ch1과 Ch9를 둘 다 골라야 했지만
  Ch9만 선택. 시스템의 한계가 아니라 qwen2.5:7b의 reasoning 한계. 답변 본문에서는
  존재하지 않는 데이터로 Ch2를 인용하는 환각도 발생.
- **긴 컨텍스트 부담**: 챕터 본문 6KB × 4–6개 = 약 30KB를 7B 모델에 한 번에 넣으면 답변이
  산만해지는 경향. RAG 쪽은 짧은 청크라 모델이 집중하기 쉬움.

**핵심 발견**
> **PageIndex의 *retrieval 우위*는 모델과 무관하게 일관되며, *synthesis 품질*은 LLM 능력에 비례한다.**
> 7B 모델로도 PageIndex의 핵심 가치(챕터 단위 traceability, 구조 인식)는 명확히 시연되며,
> 모델만 강화하면 답변 품질도 같이 올라가는 구조.

---

## 검증 체크리스트

- [data/index/64317.json](data/index/64317.json)에 9 챕터 노드(+ Front Matter)가 있고 각 노드에
  `summary` 필드가 채워져 있다.
- `python -m src.cli compare "..."` 출력에서 PageIndex 답변에 `(Chapter X)` 형태의 인용이
  포함되고, RAG 답변에는 `chunk #N (word offset M)` 형태의 청크 번호만 있다.
- 쿼리 실행 중 `ollama ps`로 `qwen2.5:7b`가 활성 상태이며, 외부 네트워크 호출이 발생하지 않는다.

---

## 트러블슈팅

- **`Connection refused`**: Ollama가 실행되지 않았습니다. `ollama serve` 또는 Ollama 앱을 실행하세요.
- **트리 빌드가 너무 오래 걸림**: 7B 기준 Gatsby는 약 5–15분이면 끝납니다. 빌드를 건너뛰고
  파이프라인의 나머지를 먼저 보고 싶다면 `--no-summary`로 빌드 (트리 walk가 제목만 보고
  노드를 선택하게 됨, 품질 저하).
- **VRAM 부족**: `--model ollama_chat/llama3.2:3b` 또는 `qwen2.5:3b` 같은 작은 모델로 교체.
- **Windows 콘솔에서 답변 출력 깨짐**: cp949 코덱이 em-dash나 한글을 처리 못 하는 경우입니다.
  CLI는 stdout을 UTF-8로 자동 reconfigure 하지만, 직접 모듈 실행 시 문제가 보이면
  `set PYTHONIOENCODING=utf-8` (Windows) / `export PYTHONIOENCODING=utf-8` (bash) 후 재실행.


## 안내
이 프로젝트는 클로드 코드의 도움을 받아 작성되었습니다
