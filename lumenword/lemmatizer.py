"""Lightweight, academic-aware English lemmatizer for vocabulary deduplication."""

from __future__ import annotations

import re

# Irregular verbs, nouns (including Latin/Greek academic plurals), and adjectives
IRREGULAR_MAP: dict[str, str] = {
    # Academic Latin / Greek plurals
    "analyses": "analysis",
    "hypotheses": "hypothesis",
    "syntheses": "synthesis",
    "theses": "thesis",
    "antitheses": "antithesis",
    "diagnoses": "diagnosis",
    "prognoses": "prognosis",
    "parentheses": "parenthesis",
    "crises": "crisis",
    "bases": "basis",
    "axes": "axis",
    "ellipses": "ellipsis",
    "criteria": "criterion",
    "phenomena": "phenomenon",
    "automata": "automaton",
    "taxa": "taxon",
    "bacteria": "bacterium",
    "spectra": "spectrum",
    "strata": "stratum",
    "media": "medium",
    "errata": "erratum",
    "curricula": "curriculum",
    "memoranda": "memorandum",
    "millennia": "millennium",
    "symposia": "symposium",
    "matrices": "matrix",
    "indices": "index",
    "appendices": "appendix",
    "vertices": "vertex",
    "cortices": "cortex",
    "vortices": "vortex",
    "apices": "apex",
    "helices": "helix",
    "loci": "locus",
    "foci": "focus",
    "nuclei": "nucleus",
    "stimuli": "stimulus",
    "radii": "radius",
    "alveoli": "alveolus",
    "bacilli": "bacillus",
    "fungi": "fungus",
    "cacti": "cactus",
    "alumni": "alumnus",
    "syllabi": "syllabus",
    "genera": "genus",
    "corpora": "corpus",
    "viscera": "viscus",
    "formulae": "formula",
    "antennae": "antenna",
    "larvae": "larva",
    "vertebrae": "vertebra",
    "nebulae": "nebula",
    "algae": "alga",
    "mice": "mouse",
    "geese": "goose",
    "teeth": "tooth",
    "feet": "foot",
    "men": "man",
    "women": "woman",
    "children": "child",
    "oxen": "ox",
    "people": "person",
    # Irregular verbs (common + academic)
    "arose": "arise",
    "arisen": "arise",
    "awoke": "awake",
    "awoken": "awake",
    "bore": "bear",
    "borne": "bear",
    "born": "bear",
    "beat": "beat",
    "beaten": "beat",
    "became": "become",
    "began": "begin",
    "begun": "begin",
    "bent": "bend",
    "bound": "bind",
    "bit": "bite",
    "bitten": "bite",
    "bled": "bleed",
    "blew": "blow",
    "blown": "blow",
    "broke": "break",
    "broken": "break",
    "bred": "breed",
    "brought": "bring",
    "built": "build",
    "burnt": "burn",
    "bought": "buy",
    "caught": "catch",
    "chose": "choose",
    "chosen": "choose",
    "clung": "cling",
    "came": "come",
    "crept": "creep",
    "dealt": "deal",
    "dug": "dig",
    "did": "do",
    "done": "do",
    "drew": "draw",
    "drawn": "draw",
    "dreamt": "dream",
    "drank": "drink",
    "drunk": "drink",
    "drove": "drive",
    "driven": "drive",
    "ate": "eat",
    "eaten": "eat",
    "fell": "fall",
    "fallen": "fall",
    "fed": "feed",
    "felt": "feel",
    "fought": "fight",
    "found": "find",
    "fled": "flee",
    "flung": "fling",
    "flew": "fly",
    "flown": "fly",
    "forbade": "forbid",
    "forbidden": "forbid",
    "forgot": "forget",
    "forgotten": "forget",
    "forgave": "forgive",
    "forgiven": "forgive",
    "froze": "freeze",
    "frozen": "freeze",
    "got": "get",
    "gotten": "get",
    "gave": "give",
    "given": "give",
    "went": "go",
    "gone": "go",
    "ground": "grind",
    "grew": "grow",
    "grown": "grow",
    "hung": "hang",
    "had": "have",
    "heard": "hear",
    "hid": "hide",
    "hidden": "hide",
    "held": "hold",
    "kept": "keep",
    "knelt": "kneel",
    "knew": "know",
    "known": "know",
    "laid": "lay",
    "led": "lead",
    "leapt": "leap",
    "learnt": "learn",
    "left": "leave",
    "lent": "lend",
    "lay": "lie",
    "lain": "lie",
    "lit": "light",
    "lost": "lose",
    "made": "make",
    "meant": "mean",
    "met": "meet",
    "misled": "mislead",
    "mistook": "mistake",
    "mistaken": "mistake",
    "overcame": "overcome",
    "overtook": "overtake",
    "overtaken": "overtake",
    "paid": "pay",
    "proven": "prove",
    "ran": "run",
    "said": "say",
    "saw": "see",
    "seen": "see",
    "sought": "seek",
    "sold": "sell",
    "sent": "send",
    "shook": "shake",
    "shaken": "shake",
    "shone": "shine",
    "shot": "shoot",
    "shown": "show",
    "shrank": "shrink",
    "shrunk": "shrink",
    "sang": "sing",
    "sung": "sing",
    "sank": "sink",
    "sunk": "sink",
    "sat": "sit",
    "slept": "sleep",
    "slid": "slide",
    "slung": "sling",
    "spoke": "speak",
    "spoken": "speak",
    "sped": "speed",
    "spent": "spend",
    "spun": "spin",
    "spat": "spit",
    "spoilt": "spoil",
    "sprang": "spring",
    "sprung": "spring",
    "stood": "stand",
    "stole": "steal",
    "stolen": "steal",
    "stuck": "stick",
    "stung": "sting",
    "strode": "stride",
    "struck": "strike",
    "stricken": "strike",
    "strung": "string",
    "strove": "strive",
    "striven": "strive",
    "swore": "swear",
    "sworn": "swear",
    "swept": "sweep",
    "swollen": "swell",
    "swam": "swim",
    "swum": "swim",
    "swung": "swing",
    "took": "take",
    "taken": "take",
    "taught": "teach",
    "tore": "tear",
    "torn": "tear",
    "told": "tell",
    "thought": "think",
    "threw": "throw",
    "thrown": "throw",
    "trod": "tread",
    "trodden": "tread",
    "underwent": "undergo",
    "undergone": "undergo",
    "understood": "understand",
    "undertook": "undertake",
    "undertaken": "undertake",
    "upheld": "uphold",
    "woke": "wake",
    "woken": "wake",
    "wore": "wear",
    "worn": "wear",
    "wove": "weave",
    "woven": "weave",
    "wept": "weep",
    "won": "win",
    "wound": "wind",
    "withdrew": "withdraw",
    "withdrawn": "withdraw",
    "withheld": "withhold",
    "withstood": "withstand",
    "wrung": "wring",
    "wrote": "write",
    "written": "write",
    # Common irregular comparatives / superlatives
    "better": "good",
    "best": "good",
    "worse": "bad",
    "worst": "bad",
    "farther": "far",
    "farthest": "far",
    "further": "far",
    "furthest": "far",
}

# Words whose endings look like inflections (-s, -ed, -ing, -er, -est) but are base forms
PROTECTED_WORDS: set[str] = {
    # -s / -es / -is / -us / -ss
    "analysis", "axis", "basis", "bias", "canvas", "chaos", "chassis", "chorus",
    "consensus", "corpus", "crisis", "diagnosis", "emphasis", "focus", "fungus",
    "gas", "genus", "hypothesis", "lens", "locus", "means", "metastasis", "mitosis",
    "mucus", "news", "nucleus", "osmosis", "pancreas", "pathogenesis", "pelvis",
    "photosynthesis", "plus", "prognosis", "prognostics", "radius", "series",
    "sinus", "species", "status", "stimulus", "stress", "surplus", "symbiosis",
    "synthesis", "tennis", "thesis", "thymus", "towards", "virus", "versus",
    "always", "sometimes", "perhaps", "besides", "across", "class", "glass",
    "grass", "mass", "pass", "process", "progress", "access", "assess", "excess",
    "express", "impress", "press", "recess", "success", "suppress", "address",
    "discuss", "focus", "bus", "thus", "us", "this", "his", "is", "was", "has",
    "does", "goes", "yes", "less", "loss", "boss", "cross", "gross", "moss",
    "toss", "miss", "kiss", "bliss", "hiss", "guess", "mess", "dress", "bless",
    "chess", "cress", "tress", "unless", "witness", "fitness", "illness",
    "darkness", "weakness", "thickness", "stiffness", "roughness", "smoothness",
    "robustness", "effectiveness", "awareness", "completeness", "correctness",
    "dynamics", "genetics", "genomics", "proteomics", "metabolomics", "statistics",
    "mathematics", "physics", "ethics", "optics", "acoustics", "kinetics",
    "thermodynamics", "bioinformatics", "epigenetics", "diagnostics", "therapeutics",
    "mechanics", "electronics", "robotics", "linguistics", "economics", "politics",
    # -ing base words
    "being", "bring", "ceiling", "cling", "darling", "during", "evening",
    "everything", "feeling", "finding", "fling", "heading", "king", "lightning",
    "meaning", "morning", "nothing", "offspring", "opening", "painting", "pudding",
    "ranking", "reading", "recording", "ring", "ruling", "sampling", "saving",
    "scaling", "screening", "seeding", "setting", "sibling", "signaling",
    "signalling", "sing", "sling", "something", "splicing", "spring", "staging",
    "sterling", "sting", "string", "swing", "thing", "timing", "training",
    "understanding", "warning", "wedding", "wing", "wiring", "wring",
    # -ed base words
    "bed", "bleed", "breed", "creed", "deed", "exceed", "feed", "freed", "greed",
    "heed", "hundred", "indeed", "inbred", "kindred", "need", "proceed", "red",
    "reed", "sacred", "seed", "shed", "shred", "sled", "speed", "steed", "succeed",
    "weed", "wicked", "naked", "aged", "biased", "unbiased",
    # -er / -est base words
    "after", "alter", "answer", "barrier", "better", "bitter", "border", "buffer",
    "cancer", "carrier", "center", "centre", "chamber", "chapter", "character",
    "cluster", "collar", "computer", "confer", "consider", "container", "copper",
    "corner", "counter", "cover", "danger", "daughter", "deliver", "diameter",
    "differ", "dinner", "discover", "disorder", "driver", "eager", "either",
    "encounter", "enter", "ever", "factor", "father", "feather", "fiber", "fibre",
    "filter", "finger", "flower", "folder", "forever", "former", "foster",
    "further", "gather", "gender", "hammer", "harbor", "header", "helper",
    "her", "here", "hinder", "however", "hunger", "hyper", "infer", "inner",
    "integer", "inter", "isomer", "ladder", "laser", "later", "latter", "layer",
    "leader", "leather", "letter", "lever", "linger", "liter", "litre", "liver",
    "lower", "manner", "marker", "master", "matter", "member", "meter", "metre",
    "monomer", "monster", "mother", "murder", "neither", "never", "number",
    "offer", "officer", "order", "other", "outer", "over", "owner", "paper",
    "parameter", "partner", "pattern", "peer", "per", "polymer", "ponder",
    "poster", "powder", "power", "prefer", "primer", "printer", "proper",
    "quarter", "rather", "reader", "recover", "refer", "register", "remember",
    "render", "scatter", "server", "sever", "shatter", "shelter", "shoulder",
    "shower", "silver", "similar", "sister", "slender", "sober", "soldier",
    "spacer", "speaker", "spider", "splinter", "stagger", "sticker", "stopper",
    "stranger", "suffer", "summer", "super", "sweater", "teacher", "temper",
    "tender", "together", "tower", "tracer", "transfer", "trigger", "under",
    "upper", "user", "utter", "vector", "wander", "water", "weather", "whether",
    "whisper", "winter", "wonder", "worker", "writer",
    "arrest", "attest", "best", "chest", "contest", "crest", "detest", "digest",
    "earnest", "forest", "guest", "harvest", "honest", "ingest", "interest",
    "invest", "manifest", "modest", "nest", "pest", "protest", "quest", "request",
    "rest", "suggest", "test", "vest", "west", "zest",
}

# Silent-e stems where stripping -ed/-ing needs restoring trailing 'e'
_RESTORE_E_PATTERNS = re.compile(
    r"(at|it|ut|iz|is|iv|id|ig|il|im|in|ir|ic|ac|ec|oc|uc|ag|eg|og|ug|ak|ek|ok|uk|"
    r"al|el|ol|ul|am|em|om|um|an|en|on|un|ap|ep|op|up|ar|er|or|ur|as|es|os|us|av|ev|ov|"
    r"az|ez|oz|uz|bl|cl|dl|fl|gl|kl|pl|tl|zl|nc|ng|rg|dg|rc|sc|st|ct|pt|lt|nt|rt|"
    r"pr|tr|cr|br|dr|fr|gr|vr|wr|th|ch|sh|ph|qu|gu)$"
)

# Common English consonant-vowel-consonant endings that DO NOT take silent -e
_NO_E_VERBS: set[str] = {
    "inhibit", "exhibit", "prohibit", "edit", "audit", "credit", "deposit",
    "elicit", "limit", "merit", "orbit", "permit", "submit", "transmit",
    "admit", "commit", "emit", "omit", "remit", "visit", "inherit", "benefit",
    "develop", "envelop", "gallop", "gossip", "happen", "listen", "open",
    "sharpen", "weaken", "strengthen", "deepen", "broaden", "flatten", "shorten",
    "soften", "tighten", "widen", "brighten", "darken", "fasten", "hasten",
    "moisten", "threaten", "worsen", "lessen", "loosen", "awaken", "dampen",
    "offer", "differ", "suffer", "buffer", "enter", "alter", "filter", "render",
    "scatter", "shatter", "cluster", "register", "trigger", "deliver", "discover",
    "recover", "consider", "remember", "encounter", "gather", "hinder", "foster",
    "ponder", "wander", "whisper", "transfer", "refer", "prefer", "infer",
    "confer", "defer", "deter", "occur", "recur", "concur", "incur",
    "target", "market", "bracket", "pocket", "budget", "carpet", "combat",
    "format", "focus", "bias", "canvas", "chorus", "process", "progress",
    "assess", "access", "express", "suppress", "compress", "depress", "repress",
    "impress", "address", "discuss", "possess", "obsess", "bypass", "encompass",
    "surpass", "amass", "harass", "embarrass", "monitor", "anchor", "author",
    "harbor", "mirror", "sponsor", "tailor", "tumor", "factor", "vector",
    "adapt", "adopt", "accept", "attempt", "corrupt", "disrupt", "erupt",
    "interrupt", "prompt", "tempt", "exempt", "sculpt", "shift", "drift",
    "lift", "sift", "craft", "draft", "graft", "waft", "predict", "depict",
    "inflict", "afflict", "conflict", "restrict", "construct", "instruct",
    "obstruct", "destruct", "conduct", "deduct", "induct", "attract", "contract",
    "detract", "distract", "extract", "interact", "retract", "subtract", "react",
    "enact", "impact", "compact", "contact", "detect", "protect", "select",
    "collect", "connect", "correct", "direct", "effect", "affect", "infect",
    "inject", "object", "project", "reject", "subject", "reflect", "neglect",
    "respect", "inspect", "expect", "suspect", "aspect", "prospect", "assert",
    "insert", "invert", "convert", "divert", "revert", "subvert", "exert",
    "alert", "avert", "report", "export", "import", "support", "transport",
    "distort", "resort", "sort", "port", "start", "chart", "part", "depart",
    "impart", "prevent", "invent", "consent", "dissent", "present", "represent",
    "absent", "comment", "ferment", "augment", "fragment", "segment", "implement",
    "supplement", "complement", "document", "experiment", "instrument", "cement",
    "align", "assign", "design", "resign", "sign", "reign", "feign", "campaign",
    "obtain", "contain", "maintain", "retain", "sustain", "attain", "detain",
    "pertain", "abstain", "explain", "complain", "remain", "strain", "train",
    "drain", "gain", "chain", "stain", "claim", "aim", "confirm", "conform",
    "inform", "perform", "reform", "transform", "deform", "form", "norm",
    "warm", "harm", "charm", "alarm", "arm", "appear", "disappear", "clear",
    "near", "hear", "fear", "gear", "tear", "wear", "bear", "pair", "repair",
    "impair", "reveal", "conceal", "heal", "seal", "deal", "peel", "feel",
    "kneel", "steal", "yield", "shield", "field", "wield", "build", "guild",
    "hold", "fold", "unfold", "mold", "scold", "blend", "bend", "defend",
    "depend", "extend", "intend", "mend", "offend", "pretend", "recommend",
    "rend", "send", "spend", "suspend", "tend", "attend", "contend", "distend",
    "portend", "transcend", "ascend", "descend", "expand", "demand", "command",
    "reprimand", "stand", "understand", "withstand", "bind", "find", "grind",
    "mind", "remind", "wind", "unwind", "surround", "abound", "astound",
    "compound", "confound", "expound", "found", "ground", "pound", "rebound",
    "resound", "round", "sound", "wound", "account", "amount", "count",
    "discount", "mount", "recount", "surmount", "point", "appoint", "disappoint",
    "anoint", "joint", "print", "sprint", "tint", "hint", "mint", "squint",
    "grant", "plant", "implant", "transplant", "slant", "want", "chant",
    "hunt", "blunt", "shunt", "stunt", "taunt", "haunt", "daunt", "flaunt",
    "vaunt", "boost", "roast", "toast", "coast", "boast", "host", "post",
    "cost", "frost", "trust", "entrust", "distrust", "adjust", "readjust",
    "exhaust", "thrust", "burst", "assist", "consist", "desist", "exist",
    "insist", "persist", "resist", "subsist", "list", "enlist", "twist",
    "test", "attest", "contest", "detest", "digest", "ingest", "invest",
    "manifest", "protest", "request", "suggest", "arrest", "harvest", "interest",
    "nest", "rest", "vest", "zest", "cast", "broadcast", "forecast", "overcast",
    "last", "blast", "contrast", "fast", "past", "mask", "unmask", "ask",
    "task", "risk", "whisk", "frisk", "mark", "remark", "spark", "bark",
    "park", "embark", "work", "network", "fork", "cork", "lurk", "shirk",
    "smirk", "link", "blink", "clink", "drink", "shrink", "sink", "stink",
    "think", "wink", "rank", "bank", "blank", "flank", "prank", "spank",
    "tank", "thank", "yank", "check", "deck", "fleck", "neck", "peck",
    "wreck", "back", "crack", "hack", "jack", "lack", "pack", "rack",
    "sack", "slack", "smack", "snack", "stack", "tack", "track", "whack",
    "attack", "block", "clock", "dock", "flock", "knock", "lock", "mock",
    "rock", "shock", "sock", "stock", "unlock", "buck", "chuck", "cluck",
    "duck", "luck", "muck", "pluck", "puck", "shuck", "suck", "tuck",
    "click", "flick", "kick", "lick", "nick", "pick", "prick", "slick",
    "stick", "tick", "trick", "control", "patrol", "enroll", "enrol",
    "compel", "dispel", "expel", "impel", "propel", "repel", "rebel",
    "excel", "cancel", "label", "level", "model", "panel", "signal", "travel",
    "equal", "rival", "total", "metal", "pedal", "medal", "channel", "funnel",
    "tunnel", "quarrel", "marvel", "unravel", "shrivel", "swivel", "bevel",
    "revel", "shovel", "grovel", "hovel", "towel", "vowel", "bowel",
}


def clean_text(raw: str) -> str:
    """Clean raw copied text, especially fixing PDF line-break hyphens."""
    if not raw:
        return ""
    # Rejoin words split across PDF lines with a trailing hyphen: "regu-\nlation" -> "regulation"
    text = re.sub(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])", r"\1\2", raw)
    # Collapse internal newlines and redundant whitespace
    text = re.sub(r"\s+", " ", text).strip()
    # Strip outer smart quotes / brackets / punctuation for single words
    stripped = text.strip(" \t\r\n\"'“”‘’()[]{}<>.,;:!?—–•·")
    return stripped


def is_single_english_word(text: str) -> bool:
    """Check if text is a single English word (allowing internal hyphen/apostrophe)."""
    return bool(re.fullmatch(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", text))


def is_likely_english(text: str) -> bool:
    """Check whether the selection contains meaningful English letters."""
    letters = re.findall(r"[A-Za-z]", text)
    if len(letters) < 2:
        return False
    cjk = re.findall(r"[\u4e00-\u9fff]", text)
    # Mostly CJK -> not English
    return len(letters) >= len(cjk)


def is_meaningful_selection(text: str) -> bool:
    """Check whether text contains meaningful letters/ideographs in any language (rejects URLs/numbers/symbols)."""
    if not text:
        return False
    stripped = text.strip()
    if not stripped:
        return False
    if re.match(r"^(?:https?://|www\.|file://)", stripped, re.IGNORECASE):
        return False
    return any(ch.isalpha() for ch in stripped)


def detect_text_language(text: str) -> str:
    """Lightweight Unicode-script & diacritic language detector for fast auto-translation."""
    s = (text or "").strip()
    if not s:
        return "en"
    if re.search(r"[\u3040-\u30ff]", s):
        return "ja"
    if re.search(r"[\uac00-\ud7af\u1100-\u11ff]", s):
        return "ko"
    if re.search(r"[\u0400-\u04ff]", s):
        return "ru"
    if re.search(r"[\u4e00-\u9fff]", s):
        return "zh-CN"
    if re.search(r"[äöüßÄÖÜ]", s):
        return "de"
    if re.search(r"[éèêëàâçùûôîïœæÉÈÊËÀÂÇÙÛÔÎÏŒÆ]", s):
        return "fr"
    if re.search(r"[ñáíóúü¿¡ÑÁÍÓÚÜ]", s):
        return "es"
    return "en"


def is_paragraph_or_sentence(text: str) -> bool:
    """Return True when selected text is a full sentence or multi-sentence paragraph rather than a word/short phrase."""
    s = (text or "").strip()
    if not s:
        return False
    lang = detect_text_language(s)
    if lang in ("zh-CN", "zh-TW", "ja", "ko"):
        if len(s) >= 10:
            return True
        return len(s) >= 6 and bool(re.search(r"[，。？！；：,.?!;]", s))
    tokens = s.split()
    if len(tokens) >= 5 or len(s) >= 42:
        return True
    if len(tokens) >= 3 and bool(re.search(r"[.?!;。？！]", s)):
        return True
    return False


_ABBREV_SPLIT_RE = re.compile(
    r"\b(?:et al|Fig|Figs|Eq|Eqs|Ref|Refs|Tab|Table|Vol|No|Dr|Prof|Mr|Mrs|Ms|St|vs|e\.g|i\.e|cf|etc|approx)\.$",
    re.IGNORECASE,
)


def extract_sentence_from_window(
    full_text: str,
    location: int,
    length: int,
    selected_word: str,
) -> str:
    """Slice a local window around a UTF-16/char range (used by macOS AXUIElement) and extract the enclosing sentence."""
    if not full_text or not selected_word:
        return ""
    loc = max(0, min(int(location), len(full_text)))
    end_idx = max(loc, min(loc + max(0, int(length)), len(full_text)))
    window = full_text[max(0, loc - 600): min(len(full_text), end_idx + 600)]
    para = re.sub(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])", r"\1\2", window)
    para = re.sub(r"\s+", " ", para).strip()
    if not para:
        return ""

    sentences: list[str] = []
    start = 0
    for m in re.finditer(r"([.!?。！？])(?:\s+|$)", para):
        e = m.end()
        chunk = para[start:e].strip()
        before = para[max(0, m.start() - 12): m.start() + 1]
        if m.group(1) == "." and (_ABBREV_SPLIT_RE.search(before) or re.search(r"\b[A-Z]\.$", before)):
            continue
        if chunk:
            sentences.append(chunk)
        start = e
    tail = para[start:].strip()
    if tail:
        sentences.append(tail)

    target_lower = selected_word.strip().lower()
    word_pat = re.compile(r"\b" + re.escape(target_lower) + r"\b", re.IGNORECASE)
    for sent in sentences:
        if word_pat.search(sent):
            s = re.sub(r"\s+", " ", sent).strip()
            return s[:477].rstrip() + "..." if len(s) > 480 else s

    prefix = target_lower[: max(3, min(len(target_lower), 5))]
    for sent in sentences:
        if target_lower in sent.lower() or prefix in sent.lower():
            s = re.sub(r"\s+", " ", sent).strip()
            return s[:477].rstrip() + "..." if len(s) > 480 else s
    return ""


def normalize_key(text: str) -> str:
    """Canonical lowercase key for storage lookup."""
    return re.sub(r"\s+", " ", clean_text(text)).lower()


def lemmatize_word(word: str) -> str:
    """Return the probable base form (lemma) of a single English word.

    Preserves phrases unchanged (lowercased).
    """
    cleaned = normalize_key(word)
    if not cleaned or " " in cleaned or len(cleaned) <= 3:
        return cleaned

    if cleaned in IRREGULAR_MAP:
        return IRREGULAR_MAP[cleaned]
    if cleaned in PROTECTED_WORDS:
        return cleaned

    # -ies -> -y (e.g. studies -> study, carries -> carry)
    if len(cleaned) > 4 and cleaned.endswith("ies"):
        return cleaned[:-3] + "y"

    # -ied -> -y (e.g. studied -> study, modified -> modify)
    if len(cleaned) > 4 and cleaned.endswith("ied"):
        return cleaned[:-3] + "y"

    # -ves -> -f / -fe (e.g. halves -> half, leaves -> leaf, shelves -> shelf)
    if len(cleaned) > 4 and cleaned.endswith("ves"):
        stem = cleaned[:-3]
        if stem in {"kni", "wi", "li"}:
            return stem + "fe"
        if stem in {"hal", "cal", "lea", "shea", "loa", "wol", "sel", "shel", "el", "thie", "scar", "whar"}:
            return stem + "f"

    # -ing (e.g. inhibiting -> inhibit, regulating -> regulate, running -> run, tying -> tie)
    if len(cleaned) > 5 and cleaned.endswith("ing"):
        stem = cleaned[:-3]
        if stem in {"dy", "ly", "ty", "vy"}:
            return stem[:-1] + "ie"
        # Doubled consonant: running -> run, stopping -> stop, modelling -> model
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            return stem[:-1]
        if len(stem) >= 4 and stem.endswith("ll") and stem[:-1] in _NO_E_VERBS:
            return stem[:-1]
        if stem in _NO_E_VERBS:
            return stem
        # Silent-e restoration: regulating -> regulate, analyzing -> analyze, creating -> create
        if _needs_trailing_e(stem):
            return stem + "e"
        return stem

    # -ed (e.g. inhibited -> inhibit, regulated -> regulate, stopped -> stop)
    if len(cleaned) > 4 and cleaned.endswith("ed"):
        stem = cleaned[:-2]
        if stem in _NO_E_VERBS:
            return stem
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            return stem[:-1]
        if len(stem) >= 4 and stem.endswith("ll") and stem[:-1] in _NO_E_VERBS:
            return stem[:-1]
        if _needs_trailing_e(stem):
            return stem + "e"
        return stem

    # -es (after ch, sh, x, z, s, o)
    if len(cleaned) > 4 and cleaned.endswith(("ches", "shes", "xes", "zes", "sses")):
        return cleaned[:-2]
    if len(cleaned) > 4 and cleaned.endswith("oes") and cleaned not in {"shoes", "canoes"}:
        return cleaned[:-2]

    # Simple -s plural / 3rd person singular
    if len(cleaned) > 3 and cleaned.endswith("s") and not cleaned.endswith(("ss", "us", "is", "as", "os")):
        return cleaned[:-1]

    return cleaned


def _needs_trailing_e(stem: str) -> bool:
    """Heuristic to decide whether a stem stripped of -ed/-ing needs trailing 'e'."""
    if len(stem) < 2:
        return False
    if stem.endswith(("at", "iz", "is", "ut", "iv", "nc", "ng", "rg", "dg", "rc", "bl", "cl", "dl", "fl", "gl", "pl", "tl", "zl", "qu", "gu")):
        # Exclude common short stems like "bat", "cat", "cut", "shut", "sing", "bring", "long"
        if len(stem) <= 3 and stem not in {"us", "ag", "ic"}:
            return False
        if stem.endswith("ng") and not stem.endswith(("ang", "eng", "ing", "ong", "ung")):
            return True
        if stem.endswith(("ang", "eng", "ong", "ung")):
            # arrange, change, challenge, plunge, sponge, lounge, range
            return stem.endswith(("rang", "chang", "leng", "plung", "spong", "loung", "hing", "fring", "ting", "sing", "cring", "imping", "infring", "reveng", "aveng", "scaveng"))
        if stem.endswith("at"):
            return len(stem) >= 4 and not stem.endswith(("bat", "cat", "chat", "flat", "pat", "rat", "sat", "tat", "vat", "wat", "format", "combat"))
        return True
    # Pattern like vowel + single consonant (e.g. mak -> make, us -> use, defin -> define, produc -> produce)
    if len(stem) >= 3 and stem[-1] in "bcdfgklmnprstvz" and stem[-2] in "aeiou" and stem[-3] not in "aeiou":
        if stem.endswith(("ic", "id", "it", "in", "on", "en", "er", "or", "ar", "al", "el", "ol", "ul", "an", "un", "um", "am", "em", "om", "op", "ap", "up", "ep")):
            # e.g. defin -> define, examin -> examine, determin -> determine, imagin -> imagine
            if stem.endswith(("fin", "min", "gin", "lin", "pin", "sin", "tin", "vin", "duc", "dic", "lic", "nic", "ric", "tic", "fac", "lac", "pac", "rac", "tac", "vac", "foc", "loc", "voc")):
                return True
            return False
        return True
    return False
