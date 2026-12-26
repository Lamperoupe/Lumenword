"""Multi-engine translation & dictionary lookup (Free Youdao/MyMemory + Optional LLM)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx

from lumenword.config import AppConfig, LANG_PROMPT_NAMES, PROMPT_PRESETS
from lumenword.i18n import tr
from lumenword.lemmatizer import (
    clean_text,
    detect_text_language,
    is_single_english_word,
    lemmatize_word,
    normalize_key,
)


@dataclass
class LookupResult:
    query: str
    headword: str
    lemma: str
    phonetic_us: str = ""
    phonetic_uk: str = ""
    audio_us_url: str = ""
    audio_uk_url: str = ""
    definitions: list[dict[str, str]] = field(default_factory=list)
    summary: str = ""
    example_sentence: str = ""
    example_translation: str = ""
    extra_examples: list[tuple[str, str]] = field(default_factory=list)
    academic_note: str = ""
    engine: str = "youdao"
    error: str = ""
    source_lang: str = "en"
    target_lang: str = "zh-CN"

    def has_content(self) -> bool:
        return bool(self.definitions or self.summary or self.academic_note)


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


class TranslationService:
    """Fast, resilient translator for words, phrases, and example sentences."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            )
        }

    def _extra_prompt_guidance(self, kind: str) -> str:
        """Build extra prompt guidance from selected discipline preset and optional custom instructions."""
        preset = PROMPT_PRESETS.get(self.config.llm_prompt_preset or "general", {})
        parts: list[str] = []
        if kind == "polish":
            if preset.get("polish_hint"):
                parts.append(preset["polish_hint"])
            if self.config.llm_custom_polish_prompt.strip():
                parts.append(self.config.llm_custom_polish_prompt.strip())
        else:
            if preset.get("word_hint"):
                parts.append(preset["word_hint"])
            if self.config.llm_custom_word_prompt.strip():
                parts.append(self.config.llm_custom_word_prompt.strip())
        return "\n".join(parts).strip()

    def resolve_lang_pair(
        self,
        text: str,
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> tuple[str, str]:
        """Resolve effective (source_lang, target_lang) with smart auto-detection and auto-flip."""
        raw_src = (source_lang or self.config.source_lang or "auto").strip()
        eff_tgt = (target_lang or self.config.target_lang or "zh-CN").strip()
        if eff_tgt == "auto":
            eff_tgt = "zh-CN"

        if raw_src == "auto":
            eff_src = detect_text_language(text)
            # Smart auto-flip so selecting Chinese while target is zh-CN translates to English
            if eff_src == eff_tgt or (eff_src in ("zh-CN", "zh-TW") and eff_tgt in ("zh-CN", "zh-TW")):
                eff_tgt = "en" if eff_src in ("zh-CN", "zh-TW") else "zh-CN"
        else:
            eff_src = raw_src
            if eff_src == eff_tgt:
                eff_tgt = "en" if eff_src in ("zh-CN", "zh-TW") else "zh-CN"
        return eff_src, eff_tgt

    def build_result_from_local(
        self,
        raw_text: str,
        local_hit: dict[str, Any],
        source_lang: str = "en",
        target_lang: str = "zh-CN",
    ) -> LookupResult:
        """Convert a storage.lookup_local_fast() dict directly into a LookupResult with zero I/O."""
        text = clean_text(raw_text)
        single_word = is_single_english_word(text)
        hw = local_hit.get("headword") or text
        audio_target = quote(hw)
        extra_ex = local_hit.get("extra_examples") or []
        audio_us = ""
        audio_uk = ""
        if source_lang == "en" and single_word:
            audio_us = f"https://dict.youdao.com/dictvoice?audio={audio_target}&type=2"
            audio_uk = f"https://dict.youdao.com/dictvoice?audio={audio_target}&type=1"
        elif source_lang in ("ja", "ko", "fr"):
            audio_us = f"https://dict.youdao.com/dictvoice?audio={audio_target}&le={source_lang}"
        return LookupResult(
            query=text,
            headword=hw,
            lemma=local_hit.get("lemma") or (lemmatize_word(hw) if single_word else normalize_key(hw)),
            phonetic_us=local_hit.get("phonetic_us") or "",
            phonetic_uk=local_hit.get("phonetic_uk") or "",
            audio_us_url=audio_us,
            audio_uk_url=audio_uk,
            definitions=local_hit.get("definitions") or [],
            summary=local_hit.get("summary") or "",
            example_sentence=extra_ex[0][0] if extra_ex else "",
            example_translation=extra_ex[0][1] if extra_ex else "",
            extra_examples=extra_ex,
            academic_note=local_hit.get("academic_note") or "",
            engine=local_hit.get("engine") or "local",
            source_lang=source_lang,
            target_lang=target_lang,
        )

    def lookup(
        self,
        raw_text: str,
        use_llm_override: bool | None = None,
        storage: Any = None,
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> LookupResult:
        """Look up a word or short phrase: sub-ms local dict/cache first, then multilingual online + optional LLM."""
        text = clean_text(raw_text)
        if not text:
            return LookupResult(query=raw_text, headword="", lemma="", error="选中内容为空")

        eff_src, eff_tgt = self.resolve_lang_pair(text, source_lang, target_lang)
        lang_pair = f"{eff_src}>{eff_tgt}"
        single_word = eff_src == "en" and is_single_english_word(text)
        result: LookupResult | None = None

        # 1. Sub-millisecond local-first lookup (en>zh-CN RAM dict + pair-isolated lookup_cache)
        if storage is not None and self.config.prefer_local_dict and use_llm_override is not True:
            local_hit = storage.lookup_local_fast(text, lang_pair=lang_pair)
            if local_hit:
                result = self.build_result_from_local(
                    text, local_hit, source_lang=eff_src, target_lang=eff_tgt
                )

        # 2. Online lookup if not found locally
        if result is None:
            if eff_src == "en" and eff_tgt == "zh-CN":
                result = self._lookup_youdao(text, single_word)
            elif eff_src in ("zh-CN", "zh-TW") and eff_tgt == "en":
                result = self._lookup_youdao_multilang(text, le="en", dict_key="ce", eff_src=eff_src, eff_tgt=eff_tgt)
            elif eff_src == "ja" and eff_tgt in ("zh-CN", "zh-TW"):
                result = self._lookup_youdao_multilang(text, le="ja", dict_key="newjc", eff_src=eff_src, eff_tgt=eff_tgt)
            elif eff_src == "ko" and eff_tgt in ("zh-CN", "zh-TW"):
                result = self._lookup_youdao_multilang(text, le="ko", dict_key="kc", eff_src=eff_src, eff_tgt=eff_tgt)
            elif eff_src == "fr" and eff_tgt in ("zh-CN", "zh-TW"):
                result = self._lookup_youdao_multilang(text, le="fr", dict_key="fc", eff_src=eff_src, eff_tgt=eff_tgt)
            else:
                result = LookupResult(
                    query=text,
                    headword=text,
                    lemma=lemmatize_word(text) if single_word else normalize_key(text),
                    engine="mymemory",
                    source_lang=eff_src,
                    target_lang=eff_tgt,
                )
                if eff_src in ("en", "ja", "ko", "fr"):
                    q_enc = quote(text)
                    result.audio_us_url = (
                        f"https://dict.youdao.com/dictvoice?audio={q_enc}&type=2"
                        if eff_src == "en"
                        else f"https://dict.youdao.com/dictvoice?audio={q_enc}&le={eff_src}"
                    )

            result.source_lang = eff_src
            result.target_lang = eff_tgt

            if not result.has_content():
                sent_trans = self.translate_sentence(
                    text, prefer_llm=False, source_lang=eff_src, target_lang=eff_tgt
                )
                if sent_trans:
                    result.summary = sent_trans
                    result.definitions = [{"pos": "译文", "meaning": sent_trans}]
                    result.engine = "mymemory"
                    result.error = ""

            # Cache successful online lookup locally (isolated by lang_pair) so repeat lookups are instant
            if storage is not None and result.has_content():
                try:
                    storage.save_lookup_cache(
                        query=text,
                        headword=result.headword,
                        lemma=result.lemma,
                        phonetic_us=result.phonetic_us,
                        phonetic_uk=result.phonetic_uk,
                        definitions=result.definitions,
                        summary=result.summary,
                        academic_note=result.academic_note,
                        extra_examples=result.extra_examples,
                        lang_pair=lang_pair,
                    )
                except Exception:
                    pass

        # 3. Optional LLM academic enrichment
        should_llm = (
            use_llm_override
            if use_llm_override is not None
            else (self.config.use_llm and self.config.llm_auto_enrich)
        )
        if should_llm and self.config.llm_api_key.strip():
            llm_res = self.lookup_with_llm(text, source_lang=eff_src, target_lang=eff_tgt)
            if not llm_res.error:
                result = self._merge_llm(result, llm_res)

        if not result.has_content() and not result.error:
            result.error = "未查到释义，请检查网络连接或尝试使用 AI 翻译"
        return result

    def _lookup_youdao(self, text: str, single_word: bool) -> LookupResult:
        lemma_guess = lemmatize_word(text) if single_word else normalize_key(text)
        res = LookupResult(
            query=text,
            headword=text,
            lemma=lemma_guess,
            engine="youdao",
        )
        url = f"https://dict.youdao.com/jsonapi_s?doctype=json&jsonversion=4&q={quote(text)}&le=en"
        try:
            with httpx.Client(timeout=6.0, follow_redirects=True, headers=self._headers) as client:
                r = client.get(url)
                r.raise_for_status()
                data: dict[str, Any] = r.json()
        except Exception as exc:
            res.error = f"词典接口暂时不可用：{exc}"
            return res

        # 1. Extract ec (English-Chinese dictionary)
        ec_word = data.get("ec", {}).get("word")
        if isinstance(ec_word, list) and ec_word:
            ec_word = ec_word[0]
        if isinstance(ec_word, dict):
            ret_phrase = ec_word.get("return-phrase")
            if isinstance(ret_phrase, dict):
                ret_phrase = ret_phrase.get("l", {}).get("i", "")
            if isinstance(ret_phrase, str) and ret_phrase.strip():
                res.headword = ret_phrase.strip()

            prototype = ec_word.get("prototype")
            if isinstance(prototype, str) and prototype.strip():
                res.lemma = normalize_key(prototype)
            elif single_word:
                res.lemma = lemmatize_word(res.headword)

            res.phonetic_us = str(ec_word.get("usphone") or "").strip()
            res.phonetic_uk = str(ec_word.get("ukphone") or "").strip()

            usspeech = str(ec_word.get("usspeech") or "").strip()
            ukspeech = str(ec_word.get("ukspeech") or "").strip()
            if usspeech:
                res.audio_us_url = f"https://dict.youdao.com/dictvoice?audio={usspeech}"
            if ukspeech:
                res.audio_uk_url = f"https://dict.youdao.com/dictvoice?audio={ukspeech}"

            trs = ec_word.get("trs") or []
            for item in trs:
                if not isinstance(item, dict):
                    continue
                if "pos" in item or "tran" in item:
                    pos = str(item.get("pos") or "").strip()
                    tran = str(item.get("tran") or "").strip()
                    if tran:
                        res.definitions.append({"pos": pos, "meaning": tran})
                elif "tr" in item:
                    # Older nested format fallback
                    try:
                        raw_t = item["tr"][0]["l"]["i"][0]
                        res.definitions.append({"pos": "", "meaning": str(raw_t)})
                    except Exception:
                        pass

        # Ensure audio URLs exist for single English words even if speech fields omitted
        if single_word:
            audio_target = quote(res.headword or text)
            if not res.audio_us_url:
                res.audio_us_url = f"https://dict.youdao.com/dictvoice?audio={audio_target}&type=2"
            if not res.audio_uk_url:
                res.audio_uk_url = f"https://dict.youdao.com/dictvoice?audio={audio_target}&type=1"

        # 2. If ec had no definitions, check fanyi or web_trans or special (academic domain terms)
        if not res.definitions:
            fanyi_tran = data.get("fanyi", {}).get("tran")
            if isinstance(fanyi_tran, str) and fanyi_tran.strip():
                res.definitions.append({"pos": "释义", "meaning": fanyi_tran.strip()})

        if not res.definitions:
            web_list = data.get("web_trans", {}).get("web-translation") or []
            if isinstance(web_list, list) and web_list:
                first_trans = web_list[0].get("trans") or []
                vals = [str(t.get("value") or "").strip() for t in first_trans if isinstance(t, dict)]
                vals = [v for v in vals if v]
                if vals:
                    res.definitions.append({"pos": "网络", "meaning": "；".join(vals[:4])})

        # 3. Extract academic / domain-specific note from `special` if available
        special_entries = data.get("special", {}).get("entries") or []
        if isinstance(special_entries, list) and special_entries:
            domain_bits: list[str] = []
            for se in special_entries[:3]:
                entry = se.get("entry") if isinstance(se, dict) else None
                if isinstance(entry, dict):
                    major = str(entry.get("major") or "").strip()
                    trs_s = entry.get("trs") or []
                    if trs_s and isinstance(trs_s[0], dict):
                        nat = str(trs_s[0].get("tr", {}).get("nat") or "").strip()
                        if major and nat:
                            domain_bits.append(f"[{major}] {nat}")
            if domain_bits:
                res.academic_note = "；".join(domain_bits)

        # 4. Build concise summary
        if res.definitions:
            res.summary = "；".join(
                f"{d['pos']} {d['meaning']}".strip() for d in res.definitions[:3]
            )

        # 5. Extract bilingual example sentences (blng_sents_part)
        pairs = data.get("blng_sents_part", {}).get("sentence-pair") or []
        if isinstance(pairs, list):
            for pair in pairs[:4]:
                if not isinstance(pair, dict):
                    continue
                sent = _strip_html(str(pair.get("sentence") or pair.get("sentence-eng") or ""))
                tran = _strip_html(str(pair.get("sentence-translation") or ""))
                if sent:
                    res.extra_examples.append((sent, tran))
            if res.extra_examples:
                res.example_sentence, res.example_translation = res.extra_examples[0]

        # 6. Also check Youdao suggest if definitions still empty
        if not res.definitions:
            try:
                s_url = f"https://dict.youdao.com/suggest?num=1&doctype=json&q={quote(text)}"
                with httpx.Client(timeout=4.0, headers=self._headers) as client:
                    sr = client.get(s_url).json()
                entries = sr.get("data", {}).get("entries") or []
                if entries:
                    explain = str(entries[0].get("explain") or "").strip()
                    if explain:
                        res.definitions.append({"pos": "", "meaning": explain})
                        res.summary = explain
            except Exception:
                pass

        return res

    def _lookup_youdao_multilang(
        self,
        text: str,
        le: str,
        dict_key: str,
        eff_src: str,
        eff_tgt: str,
    ) -> LookupResult:
        """Query Youdao multilingual dictionaries (ce: ZH->EN, newjc: JA->ZH, kc: KO->ZH, fc: FR->ZH)."""
        res = LookupResult(
            query=text,
            headword=text,
            lemma=normalize_key(text),
            engine=f"youdao_{dict_key}",
            source_lang=eff_src,
            target_lang=eff_tgt,
        )
        url = f"https://dict.youdao.com/jsonapi_s?doctype=json&jsonversion=4&q={quote(text)}&le={le}"
        try:
            with httpx.Client(timeout=6.0, follow_redirects=True, headers=self._headers) as client:
                r = client.get(url)
                r.raise_for_status()
                data: dict[str, Any] = r.json()
        except Exception as exc:
            res.error = f"词典接口暂时不可用：{exc}"
            return res

        if dict_key == "ce":
            ce_word = data.get("ce", {}).get("word")
            if isinstance(ce_word, list) and ce_word:
                ce_word = ce_word[0]
            if isinstance(ce_word, dict):
                for item in (ce_word.get("trs") or [])[:6]:
                    if not isinstance(item, dict):
                        continue
                    en_word = str(item.get("#text") or "").strip()
                    zh_note = str(item.get("#tran") or "").strip().strip("；;")
                    if en_word:
                        meaning = f"{en_word}（{zh_note}）" if zh_note else en_word
                        res.definitions.append({"pos": "EN", "meaning": meaning})
                if res.definitions:
                    first_en = str((ce_word.get("trs") or [{}])[0].get("#text") or "").strip()
                    if first_en:
                        res.audio_us_url = f"https://dict.youdao.com/dictvoice?audio={quote(first_en)}&type=2"
        elif dict_key == "newjc":
            nj_word = data.get("newjc", {}).get("word")
            if isinstance(nj_word, list) and nj_word:
                nj_word = nj_word[0]
            if isinstance(nj_word, dict):
                head = nj_word.get("head") or {}
                if isinstance(head, dict):
                    hw = str(head.get("hw") or text).strip()
                    res.headword = hw
                    pjm = str(head.get("pjm") or "").strip()
                    rs = str(head.get("rs") or "").strip()
                    tone = str(head.get("tone") or "").strip()
                    phon = " ".join(x for x in (pjm + tone, rs) if x).strip()
                    if phon:
                        res.phonetic_us = phon
                res.audio_us_url = f"https://dict.youdao.com/dictvoice?audio={quote(res.headword)}&le=ja"
                for sense in (nj_word.get("sense") or [])[:5]:
                    if not isinstance(sense, dict):
                        continue
                    pos = str(sense.get("cx") or "").strip()
                    for phr in (sense.get("phrList") or [])[:3]:
                        if not isinstance(phr, dict):
                            continue
                        jmsy = _strip_html(str(phr.get("jmsy") or "")).strip()
                        if jmsy:
                            res.definitions.append({"pos": pos, "meaning": jmsy})
                        ljs = phr.get("lj") or []
                        ljts = phr.get("ljT") or []
                        for s_ja, s_zh in zip(ljs[:2], ljts[:2]):
                            s_ja_c = _strip_html(str(s_ja))
                            s_zh_c = _strip_html(str(s_zh))
                            if s_ja_c and len(res.extra_examples) < 4:
                                res.extra_examples.append((s_ja_c, s_zh_c))
                if res.extra_examples:
                    res.example_sentence, res.example_translation = res.extra_examples[0]
        elif dict_key in ("kc", "fc"):
            wlist = data.get(dict_key, {}).get("word")
            wobj = wlist[0] if isinstance(wlist, list) and wlist else (wlist if isinstance(wlist, dict) else None)
            if isinstance(wobj, dict):
                phone = str(wobj.get("phone") or "").strip()
                if phone:
                    res.phonetic_us = phone
                res.audio_us_url = f"https://dict.youdao.com/dictvoice?audio={quote(text)}&le={le}"
                for tr_grp in (wobj.get("trs") or [])[:5]:
                    if not isinstance(tr_grp, dict):
                        continue
                    pos = str(tr_grp.get("pos") or "").strip()
                    for tr in (tr_grp.get("tr") or [])[:3]:
                        if not isinstance(tr, dict):
                            continue
                        l_items = tr.get("l", {}).get("i") or []
                        if isinstance(l_items, str):
                            l_items = [l_items]
                        meaning = "；".join(_strip_html(str(x)) for x in l_items if str(x).strip())
                        if meaning:
                            res.definitions.append({"pos": pos, "meaning": meaning})
                        exams = tr.get("exam", {}).get("i") or []
                        for ex in exams[:2]:
                            if not isinstance(ex, dict):
                                continue
                            f_i = ex.get("f", {}).get("l", {}).get("i") or []
                            n_i = ex.get("n", {}).get("l", {}).get("i") or []
                            s_src = f_i[0] if isinstance(f_i, list) and f_i else (f_i if isinstance(f_i, str) else "")
                            s_tgt = n_i[0] if isinstance(n_i, list) and n_i else (n_i if isinstance(n_i, str) else "")
                            if s_src and len(res.extra_examples) < 4:
                                res.extra_examples.append((_strip_html(str(s_src)), _strip_html(str(s_tgt))))
                if res.extra_examples:
                    res.example_sentence, res.example_translation = res.extra_examples[0]

        # Web translation fallback if structured dictionary block was empty
        if not res.definitions:
            web_list = data.get("web_trans", {}).get("web-translation") or []
            if isinstance(web_list, list) and web_list:
                first_trans = web_list[0].get("trans") or []
                vals = [str(t.get("value") or "").strip() for t in first_trans if isinstance(t, dict)]
                vals = [v for v in vals if v]
                if vals:
                    res.definitions.append({"pos": "译文", "meaning": "；".join(vals[:4])})

        if res.definitions:
            res.summary = "；".join(f"{d['pos']} {d['meaning']}".strip() for d in res.definitions[:3])
        return res

    def translate_sentence(
        self,
        sentence: str,
        prefer_llm: bool = True,
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> str:
        """Translate a sentence into the configured target language."""
        sentence = clean_text(sentence)
        if not sentence:
            return ""

        eff_src, eff_tgt = self.resolve_lang_pair(sentence, source_lang, target_lang)

        if prefer_llm and self.config.use_llm and self.config.llm_api_key.strip():
            llm_tr = self._translate_sentence_llm(sentence, source_lang=eff_src, target_lang=eff_tgt)
            if llm_tr:
                return llm_tr

        # Primary free sentence translation: MyMemory (supports all ISO language pairs)
        try:
            url = (
                "https://api.mymemory.translated.net/get"
                f"?q={quote(sentence[:480])}&langpair={quote(eff_src)}|{quote(eff_tgt)}"
            )
            with httpx.Client(timeout=7.0, follow_redirects=True, headers=self._headers) as client:
                r = client.get(url)
                r.raise_for_status()
                data = r.json()
                translated = str(data.get("responseData", {}).get("translatedText") or "").strip()
                if translated and translated.upper() != "QUERY LENGTH LIMIT EXCEEDED":
                    return translated
        except Exception:
            pass

        # Secondary fallback: Youdao jsonapi fanyi block (for EN -> ZH)
        if eff_src == "en" and eff_tgt in ("zh-CN", "zh-TW"):
            try:
                url = f"https://dict.youdao.com/jsonapi_s?doctype=json&jsonversion=4&q={quote(sentence[:300])}&le=en"
                with httpx.Client(timeout=6.0, follow_redirects=True, headers=self._headers) as client:
                    data = client.get(url).json()
                    fanyi = data.get("fanyi", {}).get("tran")
                    if isinstance(fanyi, str) and fanyi.strip():
                        return fanyi.strip()
            except Exception:
                pass

        return ""

    def translate_paragraph(
        self,
        text: str,
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> tuple[str, str]:
        """Translate a long sentence or multi-sentence academic paragraph (LLM if enabled, else chunked MyMemory)."""
        cleaned = re.sub(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])", r"\1\2", text or "")
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if not cleaned:
            return "", ""

        eff_src, eff_tgt = self.resolve_lang_pair(cleaned, source_lang, target_lang)

        if self.config.use_llm and self.config.llm_api_key.strip():
            llm_tr = self._translate_sentence_llm(cleaned, source_lang=eff_src, target_lang=eff_tgt)
            if llm_tr:
                return llm_tr, "llm"

        # Chunk long paragraphs at sentence boundaries so MyMemory's ~500-char limit is respected
        if len(cleaned) <= 440:
            tr_text = self.translate_sentence(cleaned, prefer_llm=False, source_lang=eff_src, target_lang=eff_tgt)
            return tr_text, "mymemory"

        parts = re.split(r"(?<=[.!?。！？])\s+", cleaned)
        chunks: list[str] = []
        buf = ""
        for p in parts:
            if not p:
                continue
            if len(buf) + len(p) + 1 <= 430:
                buf = f"{buf} {p}".strip() if buf else p
            else:
                if buf:
                    chunks.append(buf)
                buf = p[:430]
        if buf:
            chunks.append(buf)

        translated_chunks: list[str] = []
        for ch in chunks:
            t = self.translate_sentence(ch, prefer_llm=False, source_lang=eff_src, target_lang=eff_tgt)
            if t:
                translated_chunks.append(t)
        sep = "" if eff_tgt in ("zh-CN", "zh-TW", "ja") else " "
        return sep.join(translated_chunks), "mymemory"

    def analyze_or_polish_paragraph(
        self,
        text: str,
        mode: str = "grammar",
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> tuple[str, str]:
        """Run AI grammar breakdown ('grammar') or publication-grade academic polish ('polish') on a sentence/paragraph."""
        cleaned = re.sub(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])", r"\1\2", text or "")
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if not cleaned:
            return "", tr("enter_sent_first", self.config.ui_lang)

        base_url = self.config.llm_base_url.strip().rstrip("/")
        api_key = self.config.llm_api_key.strip()
        model = self.config.llm_model.strip()
        if not (base_url and api_key and model):
            return "", tr("para_need_ai", self.config.ui_lang)

        eff_src, eff_tgt = self.resolve_lang_pair(cleaned, source_lang, target_lang)
        src_name = LANG_PROMPT_NAMES.get(eff_src, eff_src)
        tgt_name = LANG_PROMPT_NAMES.get(eff_tgt, eff_tgt)
        ui_explain_lang = "English" if self.config.ui_lang == "en" else "简体中文"
        domain = self.config.llm_domain_hint.strip() or "科研文献 / 学术论文"
        extra_hint = self._extra_prompt_guidance("polish")
        extra_block = f"\nAdditional style instructions: {extra_hint}\n" if extra_hint else ""

        if mode == "polish":
            prompt = (
                f"You are an expert academic editor in '{domain}'.\n"
                f"Polish and refine the following {src_name} academic text into concise, natural, publication-ready {src_name} "
                f"(Nature/Science journal style), preserving the exact scientific meaning.{extra_block}\n"
                f"Then provide 2–3 brief bullet points in {ui_explain_lang} explaining the key improvements.\n\n"
                f"Text:\n{cleaned}"
            )
        else:
            prompt = (
                f"You are an expert academic reading assistant in '{domain}'.\n"
                f"Analyze the following {src_name} sentence/paragraph concisely in {ui_explain_lang} "
                f"(target translation language: {tgt_name}) using 3 short sections:{extra_block}\n"
                "1. Core Main Clause (核心主干)\n"
                "2. Clauses & Logical Structure (从句与逻辑拆解)\n"
                "3. Key Academic Expressions (关键学术表达)\n\n"
                f"Text:\n{cleaned}"
            )

        try:
            with httpx.Client(timeout=24.0, follow_redirects=True) as client:
                r = client.post(
                    f"{base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "temperature": 0.25,
                        "messages": [
                            {"role": "system", "content": "Be concise, structured, and accurate. Avoid markdown code fences."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                r.raise_for_status()
                content = r.json()["choices"][0]["message"]["content"].strip()
                return content, ""
        except Exception as exc:
            return "", f"AI 请求失败：{exc}" if self.config.ui_lang != "en" else f"AI request failed: {exc}"

    def lookup_with_llm(
        self,
        text: str,
        context_sentence: str = "",
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> LookupResult:
        """Call configured OpenAI-compatible LLM for academic-grade multilingual lookup."""
        eff_src, eff_tgt = self.resolve_lang_pair(text, source_lang, target_lang)
        src_name = LANG_PROMPT_NAMES.get(eff_src, eff_src)
        tgt_name = LANG_PROMPT_NAMES.get(eff_tgt, eff_tgt)
        res = LookupResult(
            query=text,
            headword=text,
            lemma=lemmatize_word(text) if (eff_src == "en" and is_single_english_word(text)) else normalize_key(text),
            engine="llm",
            source_lang=eff_src,
            target_lang=eff_tgt,
        )
        base_url = self.config.llm_base_url.strip().rstrip("/")
        api_key = self.config.llm_api_key.strip()
        model = self.config.llm_model.strip()
        if not (base_url and api_key and model):
            res.error = "请先在设置中填写完整的 AI 接口地址、API Key 和模型名称"
            return res

        domain = self.config.llm_domain_hint.strip() or "科研文献 / 学术论文"
        extra_hint = self._extra_prompt_guidance("word")
        extra_block = f"\n补充要求：{extra_hint}" if extra_hint else ""
        ctx_part = f"\n所在原句：{context_sentence}" if context_sentence.strip() else ""
        prompt = (
            f"你是一位擅长阅读「{domain}」的多语种学术词典助手。\n"
            f"请将{src_name}词条「{text}」解析并翻译为{tgt_name}。{ctx_part}{extra_block}\n"
            "严格只返回 JSON 对象（不要 Markdown 代码块），字段如下：\n"
            f'{{"headword":"原形词条","phonetic_us":"读音/音标/假名/拼音（不含斜杠，无则留空）",'
            f'"definitions":[{{"pos":"词性如v./n./adj.","meaning":"简明{tgt_name}释义"}}],'
            f'"academic_note":"用{tgt_name}写出在学术文献中的常见语境含义或用法提示（精炼1句话）",'
            f'"example_sentence":"1条地道的{src_name}学术例句","example_translation":"该例句的自然{tgt_name}翻译"}}'
        )

        try:
            with httpx.Client(timeout=18.0, follow_redirects=True) as client:
                r = client.post(
                    f"{base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "temperature": 0.2,
                        "messages": [
                            {"role": "system", "content": "You return concise, valid JSON only."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                r.raise_for_status()
                content = r.json()["choices"][0]["message"]["content"].strip()
            # Strip accidental code fences
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.DOTALL).strip()
            parsed = json.loads(content)
            hw = str(parsed.get("headword") or text).strip()
            res.headword = hw
            res.lemma = normalize_key(hw) if is_single_english_word(hw) else res.lemma
            res.phonetic_us = str(parsed.get("phonetic_us") or "").strip().strip("/")
            defs = parsed.get("definitions") or []
            if isinstance(defs, list):
                for d in defs:
                    if isinstance(d, dict) and d.get("meaning"):
                        res.definitions.append({
                            "pos": str(d.get("pos") or "").strip(),
                            "meaning": str(d.get("meaning") or "").strip(),
                        })
            res.academic_note = str(parsed.get("academic_note") or "").strip()
            res.example_sentence = str(parsed.get("example_sentence") or "").strip()
            res.example_translation = str(parsed.get("example_translation") or "").strip()
            if res.definitions:
                res.summary = "；".join(f"{d['pos']} {d['meaning']}".strip() for d in res.definitions[:3])
        except Exception as exc:
            res.error = f"AI 翻译请求失败：{exc}"
        return res

    def analyze_word_in_sentence(
        self,
        word: str,
        sentence: str,
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> tuple[str, str, str]:
        """Translate sentence and give AI contextual meaning of `word` specifically in `sentence`.

        Returns:
            (sentence_translation, context_meaning, error_message)
        """
        word = clean_text(word)
        sentence = clean_text(sentence)
        if not sentence:
            return "", "", "请先输入或捕获例句"

        eff_src, eff_tgt = self.resolve_lang_pair(sentence or word, source_lang, target_lang)
        src_name = LANG_PROMPT_NAMES.get(eff_src, eff_src)
        tgt_name = LANG_PROMPT_NAMES.get(eff_tgt, eff_tgt)

        base_url = self.config.llm_base_url.strip().rstrip("/")
        api_key = self.config.llm_api_key.strip()
        model = self.config.llm_model.strip()

        if base_url and api_key and model:
            domain = self.config.llm_domain_hint.strip() or "科研文献 / 学术论文"
            prompt = (
                f"你是一位擅长阅读「{domain}」的多语种学术翻译专家。\n"
                f"源语言：{src_name}，目标语言：{tgt_name}\n"
                f"目标词条：{word}\n"
                f"所在原句：{sentence}\n"
                "请严格只返回一个 JSON 对象（不要 Markdown 代码块）：\n"
                f'{{"translation":"原句准确自然的{tgt_name}翻译",'
                f'"context_meaning":"用{tgt_name}写出该词条在这句话里的具体词性与精准语境释义（简明扼要，1句话）"}}'
            )
            try:
                with httpx.Client(timeout=18.0, follow_redirects=True) as client:
                    r = client.post(
                        f"{base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model,
                            "temperature": 0.2,
                            "messages": [
                                {"role": "system", "content": "Return concise, valid JSON only."},
                                {"role": "user", "content": prompt},
                            ],
                        },
                    )
                    r.raise_for_status()
                    content = r.json()["choices"][0]["message"]["content"].strip()
                content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.DOTALL).strip()
                parsed = json.loads(content)
                tr = str(parsed.get("translation") or "").strip()
                cm = str(parsed.get("context_meaning") or "").strip()
                if tr or cm:
                    return tr, cm, ""
            except Exception as exc:
                fallback_tr = self.translate_sentence(
                    sentence, prefer_llm=False, source_lang=eff_src, target_lang=eff_tgt
                )
                return fallback_tr, "", f"AI 句中释义失败（已回退免费译文）：{exc}"

        # No LLM configured: still translate sentence cleanly
        tr = self.translate_sentence(
            sentence, prefer_llm=False, source_lang=eff_src, target_lang=eff_tgt
        )
        return tr, "", "未配置 AI API Key（可在设置中连接后自动生成句中语境释义）"

    def _translate_sentence_llm(
        self,
        sentence: str,
        source_lang: str | None = None,
        target_lang: str | None = None,
    ) -> str:
        base_url = self.config.llm_base_url.strip().rstrip("/")
        api_key = self.config.llm_api_key.strip()
        model = self.config.llm_model.strip()
        if not (base_url and api_key and model):
            return ""
        eff_src, eff_tgt = self.resolve_lang_pair(sentence, source_lang, target_lang)
        src_name = LANG_PROMPT_NAMES.get(eff_src, eff_src)
        tgt_name = LANG_PROMPT_NAMES.get(eff_tgt, eff_tgt)
        try:
            with httpx.Client(timeout=15.0, follow_redirects=True) as client:
                r = client.post(
                    f"{base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "temperature": 0.2,
                        "messages": [
                            {
                                "role": "system",
                                "content": f"将以下{src_name}学术句子翻译为自然、准确的{tgt_name}。只返回译文本身，不要任何解释。",
                            },
                            {"role": "user", "content": sentence},
                        ],
                    },
                )
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"].strip()
        except Exception:
            return ""

    def fetch_available_models(self) -> tuple[bool, list[str], str]:
        """Query {base_url}/models using the configured API key and return selectable models."""
        base_url = self.config.llm_base_url.strip().rstrip("/")
        api_key = self.config.llm_api_key.strip()
        if not base_url:
            return False, [], "请先填写 Base URL"
        if not api_key:
            return False, [], "请先填写 API Key"

        url = f"{base_url}/models"
        try:
            with httpx.Client(timeout=12.0, follow_redirects=True) as client:
                r = client.get(
                    url,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Accept": "application/json",
                    },
                )
                if r.status_code == 401:
                    return False, [], "鉴权失败（401）：请检查 API Key 是否正确或已过期"
                if r.status_code == 403:
                    return False, [], "权限不足（403）：当前 API Key 无权访问该接口"
                if r.status_code == 404:
                    return False, [], "接口不存在（404）：请检查 Base URL（通常需包含 /v1）"
                r.raise_for_status()
                payload = r.json()
        except httpx.TimeoutException:
            return False, [], "请求超时：请检查网络连接或 Base URL 是否可达"
        except Exception as exc:
            return False, [], f"获取模型列表失败：{exc}"

        raw_ids: list[str] = []
        items: Any = []
        if isinstance(payload, dict):
            if isinstance(payload.get("data"), list):
                items = payload["data"]
            elif isinstance(payload.get("models"), list):
                items = payload["models"]
        elif isinstance(payload, list):
            items = payload

        for item in items:
            if isinstance(item, str):
                mid = item.strip()
            elif isinstance(item, dict):
                mid = str(item.get("id") or item.get("name") or "").strip()
            else:
                continue
            if mid.startswith("models/"):
                mid = mid[len("models/"):]
            if mid:
                raw_ids.append(mid)

        unique_ids = sorted(set(raw_ids), key=lambda s: s.lower())
        if not unique_ids:
            return False, [], "连接成功，但接口未返回模型列表（你仍可手动输入模型名称）"

        # Prefer chat/text models over audio/embedding/image-only utilities
        non_chat_tokens = (
            "embedding", "embed", "whisper", "tts", "dall-e", "moderation",
            "rerank", "bge-", "speech", "audio", "transcribe", "imagen", "veo",
        )
        chat_models = [m for m in unique_ids if not any(tok in m.lower() for tok in non_chat_tokens)]
        final_models = chat_models if chat_models else unique_ids
        return True, final_models, f"连接成功！共获取到 {len(final_models)} 个可用模型，请在下方自由选择"

    def test_llm_connection(self) -> tuple[bool, str]:
        """Quick connectivity check for Settings dialog."""
        base_url = self.config.llm_base_url.strip().rstrip("/")
        api_key = self.config.llm_api_key.strip()
        model = self.config.llm_model.strip()
        if not (base_url and api_key and model):
            return False, "请先填写 Base URL、API Key 并选择模型"
        try:
            with httpx.Client(timeout=14.0, follow_redirects=True) as client:
                r = client.post(
                    f"{base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "max_tokens": 16,
                        "messages": [{"role": "user", "content": "Reply with OK"}],
                    },
                )
                r.raise_for_status()
                reply = r.json()["choices"][0]["message"]["content"].strip()
                return True, f"模型「{model}」对话测试成功：{reply[:40]}"
        except Exception as exc:
            return False, f"模型「{model}」测试失败：{exc}"

    @staticmethod
    def _merge_llm(base: LookupResult, llm: LookupResult) -> LookupResult:
        """Merge LLM academic insights onto the fast free dictionary result."""
        if llm.academic_note:
            base.academic_note = llm.academic_note
        if not base.definitions and llm.definitions:
            base.definitions = llm.definitions
            base.summary = llm.summary
        if llm.example_sentence:
            base.example_sentence = llm.example_sentence
            base.example_translation = llm.example_translation
            base.extra_examples.insert(0, (llm.example_sentence, llm.example_translation))
        if not base.phonetic_us and llm.phonetic_us:
            base.phonetic_us = llm.phonetic_us
        base.engine = f"{base.engine}+llm"
        base.error = ""
        return base
