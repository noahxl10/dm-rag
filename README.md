# Time-based Message RAG

A lightweight Python prototype for testing time-aware retrieval over message-style data. It is currently focused on conversation, project, and timestamp boundaries rather than serving an HTTP API.

I want to answer the question "Is it possible to treat conversational context (email threads, DMs) slightly differently than everything else to get better results?"

Some desires/requirements:
1. Same-day messages from other "projects" must not leak in.
2. Same-project messages from other conversations must not leak in.
3. Next-day or previous-day messages must not leak in.
4. Lexical scoring only happens after those filters.
5. The output should be inspectable: selected chunks, scores, facts, and source messages are visible.


## Flow

Message -> Chunk -> Fact + Tokens -> Filter -> Score -> Answer

At a high level,

Creating the graph:
1. Sorts input messages
2. Chunks
3. Extracts temporal facts
4. Builds nodes
5. Builds index

Retrieval:
1. Parses date window from input query
2. Filters chunks to remove anything not applicable
3. Scores chunks on relevance
4. Attaches facts from relevant chunks
5. Create response

#### Chunking
Messages get chunked based on project ID, conversation ID, and timestamp bucket. 
The timestamp bucket size can get adjusted, but defaults to 30 minutes.
A chunk also has a context header which is metadata about it with the project, conversation, and timestamp of the message so that lexical scoring can hit those terms.
 
#### Temporal Facts
Overall, it looks like this:
````
   subject: acme-impl
   relation: had blocker
   object: The SSO redirect mismatch is still the blocker for the pilot.
   occurred_at: 2026-05-28T15:00:00Z
   chunk_id: chunk:acme:acme-impl:2026-05-28T15:00:00+00:0
````

#### Indexing
First, messages get sorted deterministically via project, congersation, timestamp, so that chunk boundaries exist REGARDLESS of input order. Otherwise, you would have to make sure all messages get fed in exact order so that chunks come one right after the other.

Second, chunks are created and put into time buckets where the timestamp of the message gets "floored" - i.e. all messages between 4pm and 5pm get put into the 4pm bucket. This should be variable, because topical conversations might end, and a new conversation comes in 5 hours later about something else. Or, if this is for a client project, all conversations with John between October 1st and December 2nd might be for Client XYZ whereas conversations with John between December 5th and January 1st might be conversations about Client ABC.

Third, temporal "facts" are extracted with OpenAI using the `OpenAIFactExtractor` in `engine/fact_extractor.py`. A fact is essentially how something relates to something else. Think ownership, blockers, risks, decisions, targets, and commitments.
````
  John decided the scope of work should change.
````
The LLM returns JSON facts with subject, relation, object, and evidence. The index adds deterministic fields like occurred_at, project_id, conversation_id, chunk_id, and fact id from the source chunk.

Fourth, time nodes are built 

#### Retrieval

Chunks must overlap the time window from the query, if it is present. Otherwise, all of the chunks outside of the time window get dropped. 

Chunks get scored ( _score() ) using bm25 using tokenizations - text tokenization, not your modern day llm tokenization ;)

Chunks then get sorted using the score, time relevance, and chunk id.

Chunks are then selected using top_k. This can be adjusted!

#### SQLite

The memory index from the temporal messages gets written to a local SQLite database for storage, bug chasing, and data inspection. 
If you want the db:
````
uv run python setup.py
````

## Structure

- `main.py`: thin CLI entrypoint for one-off demos, evals, queries, and SQLite export.
- `setup.py`: initializes `.data/timebased_message_rag.sqlite3` for embeddings, messages, chunks, graph data, retrieval runs, and eval runs.
- `data/`: sample Microsoft Graph and Codex Teams connector-style message fixtures plus boundary eval cases.
- `engine/`: split implementation modules:
  - `models.py`: shared Pydantic models.
  - `fact_extractor.py`: OpenAI-backed temporal fact extraction.
  - `temporal_message.py`: index, temporal facts, time nodes, retrieval, and SQLite export.
  - `chunker.py`: message chunking.
  - `tokenizer.py`: lexical tokenization and date regexes.
  - `utils.py`: date parsing and text helpers.
  - `response.py`: response synthesis.
  - `eval.py`: sample messages and eval runner.

## OpenAI configuration

Fact extraction requires an OpenAI API key. Copy `.env.example` to `.env` and set:

```bash
OPENAI_API_KEY=sk-your-key-here
OPENAI_FACT_MODEL=gpt-4o-mini
```

`OPENAI_FACT_MODEL` is optional; it defaults to `gpt-4o-mini`.

## Commands

```bash
uv sync
cp .env.example .env
uv run python setup.py --reset
uv run python main.py --demo
uv run python main.py --eval
uv run python main.py --eval --json
uv run python main.py --query "What did the Acme implementation conversation entail on May 28, 2026?" --project acme --conversation acme-impl
uv run python main.py --sqlite .data/exported_index.sqlite3
```

## Tool usage
Why SQLite? Because it's easy, fast, and cheap.
Why Pydantic? Runtime validation!! Correcting data types on the fly!! Transparent schemas!! And other stuff...
Why Python? Well, it's easier to read. And performant enough for this. I will port it to TS if it ever gets too slow.

## Notes

The implementation is loosely based on LightRAG-style ideas: stable source IDs, chunk metadata, graph-like extracted facts, and retrieval that applies structured filters before ranking text. The local eval data is intentionally small so it is easy to inspect and change while testing boundary behavior. This should expand as i continue to work on this project.
