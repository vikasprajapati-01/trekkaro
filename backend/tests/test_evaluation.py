from statistics import quantiles
from time import perf_counter
from unittest.mock import patch

from sqlalchemy import select, func

from app.api.v1.endpoints.chat import chat, ChatRequest
from app.ml.rag.retriever import retrieve
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.trek_embedding import TrekEmbedding
from app.core.booking_rules import next_start_date
from evaluation.questions import questions, WORDS, name, key


def vector(text):
    # Two ambiguous synonyms deliberately place the intended item second.
    values = [float(w in text) for w in WORDS] + [0.] * (768 - len(WORDS))
    if text.startswith("Describe") and ("oak" in text or "elm" in text):
        values[0] = 1.1
    return values


def percentiles(times):
    cuts = quantiles(times, n=100, method="inclusive")
    return round(cuts[49], 3), round(cuts[94], 3)


async def test_offline_catalogue(db, capsys):
    day = next_start_date()
    for i, word in enumerate(WORDS):
        description = f"The path runs through a {word} grove."
        db.add(Trek(id=key(i), name=name(i), description=description, region="Example valley",
                    duration_days=i + 2, altitude=1000 + i * 100, difficulty="Easy" if i % 2 == 0 else "Hard",
                    embedding_status="ready"))
        await db.flush()
        db.add(TrekBatch(trek_id=key(i), price=2000 + i * 100, seats_total=5, seats_available=3,
                         start_date=day, end_date=day))
        db.add(TrekEmbedding(trek_id=key(i), content=description, embedding=vector(description)))
    await db.flush()

    ranks, times, retrieval_times = [], [], []
    correct = abstained = supported = generated = lexical = strict = 0
    with patch("app.ml.rag.retriever.embed_query", side_effect=vector) as embed, \
            patch("app.ml.rag.generator.client") as provider:
        # A mock that always selects the first record exposes ranking errors.
        provider.models.generate_content.return_value.text = "0"
        await retrieve("Describe cedar", db)
        embed.reset_mock()
        for case in questions():
            body = ChatRequest.model_validate(case)
            start = perf_counter()
            result = await chat(body, None, db)
            times.append((perf_counter() - start) * 1000)
            expected = case["relevant"]
            assert (result.status == "insufficient") == case["abstain"]
            if case["abstain"]:
                abstained += 1
                assert not result.sources
                continue
            ids = [s.id for s in result.sources]
            match = ids == expected and all(fact in result.answer for fact in case["facts"])
            if case["category"] == "description":
                generated += 1
                source = await db.get(Trek, ids[0])
                supported += source.description in result.answer
                start = perf_counter()
                rows = await retrieve(body.question, db)
                retrieval_times.append((perf_counter() - start) * 1000)
                ranks.append([t.id for t in rows].index(expected[0]) + 1)
                closer = await retrieve(body.question, db, max_distance=0.2)
                strict += expected[0] in [t.id for t in closer]
                term = body.question.split()[-1]
                hits = await db.scalars(select(Trek.id).where(
                    func.to_tsvector("simple", Trek.description).op("@@")(func.plainto_tsquery("simple", term))))
                lexical += list(hits) == expected
            else:
                assert match, case["id"]
            correct += match
        assert provider.models.generate_content.call_count == generated == 12
        assert embed.call_count == 3 * generated
    assert ranks == [1] * 10 + [2, 2]
    assert (correct, abstained, supported, strict, lexical) == (82, 36, 12, 10, 12)
    with capsys.disabled():
        print(f"Evaluation correct={correct}/84 abstain={abstained}/36 supported={supported}/12 "
              f"R1={ranks.count(1)}/12 R3={len(ranks)}/12 MRR={sum(1/r for r in ranks)/12:.3f} "
              f"strict={strict} FTS={lexical} retrieval_ms={percentiles(retrieval_times)} "
              f"handler_ms={percentiles(times)}", flush=True)
