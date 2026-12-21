# -*- coding: utf-8 -*-
"""Apprendre l'arabe : lettres, phonétique, rôle dans la phrase, questions."""
import hashlib
import random

try:
    import arabic_reshaper
except Exception:
    arabic_reshaper = None

# (id, lettre, nom, nom arabe (pour l'audio), phonétique, astuce, mot arabe, translittération, sens,
#  famille de son, type de rôle, rôle dans la phrase)
RAW = [
    ("alif", "ا", "Alif", "ألف", "â (a long)", "Elle ne se prononce pas seule : elle allonge un « a » (bâ, dâl…).",
     "أَب", "ab", "père", "a", "voyelle",
     "Allonge le son « a » (bâb, kitâb) et sert de support à la hamza"),
    ("ba", "ب", "Bâ", "باء", "b comme bateau", "Un seul point en dessous de sa « coupe » ouverte.",
     "بَاب", "bâb", "porte", "b", "prep",
     "Préposition collée au mot : « avec, par, dans » (بِالقَلَم : avec le stylo)"),
    ("ta", "ت", "Tâ", "تاء", "t comme table", "Deux points au-dessus de la coupe.",
     "تُفَّاح", "tuffâh", "pomme", "t", "prefixe",
     "Préfixe du présent pour « tu » ou « elle » (تَكْتُبُ : tu écris, elle écrit)"),
    ("tha", "ث", "Thâ", "ثاء", "th (langue entre les dents, comme « think » en anglais)",
     "Trois points au-dessus. Place la langue entre les dents, puis souffle.",
     "ثَلَاثَة", "thalâtha", "trois", "th", "conj",
     "Fait partie de ثُمَّ « puis, ensuite », qui enchaîne deux actions"),
    ("jim", "ج", "Jîm", "جيم", "dj comme djinn", "Un point dans le ventre de la lettre.",
     "جَمَل", "jamal", "chameau", "dj", "racine",
     "Simple consonne de racine, comme dans جَمِيل « beau » ou جَنَّة « jardin »"),
    ("ha", "ح", "Hâ (gorge)", "حاء", "h soufflé du fond de la gorge (comme sur une vitre à embuer)",
     "Aucun point. Le souffle vient de la gorge, plus fort que le « h » français.",
     "حَلِيب", "halîb", "lait", "h", "racine",
     "Simple consonne de racine, comme dans الحَمْد « la louange »"),
    ("kha", "خ", "Khâ", "خاء", "kh (comme la « jota » espagnole)", "Un point au-dessus : un raclement au fond de la gorge.",
     "خُبْز", "khubz", "pain", "h", "racine",
     "Simple consonne de racine, comme dans خَيْر « le bien »"),
    ("dal", "د", "Dâl", "دال", "d comme datte", "Elle ne s'attache jamais à la lettre suivante.",
     "دَار", "dâr", "maison", "d", "noconnect",
     "Ne se lie jamais à la lettre suivante (دِين : religion)"),
    ("dhal", "ذ", "Dhâl", "ذال", "dh (comme « this » en anglais)", "Comme dâl avec un point. Elle ne se lie pas à la suivante.",
     "ذَهَب", "dhahab", "or", "th", "noconnect",
     "Ne se lie pas à la suivante ; on la trouve dans ذَلِكَ « cela »"),
    ("ra", "ر", "Râ", "راء", "r roulé (pointe de la langue)", "Elle descend sous la ligne et ne se lie pas à la suivante.",
     "رَجُل", "rajul", "homme", "r", "noconnect",
     "Ne se lie pas à la suivante (رَبّ : Seigneur)"),
    ("zay", "ز", "Zây", "زاي", "z comme zèbre", "Comme râ avec un point au-dessus.",
     "زَيْت", "zayt", "huile", "z", "noconnect",
     "Ne se lie pas à la suivante (زَكَاة : aumône légale)"),
    ("sin", "س", "Sîn", "سين", "s comme soleil", "Trois « dents » sans point.",
     "سَمَك", "samak", "poisson", "s", "futur",
     "Préfixe qui annonce le futur proche (سَيَكْتُبُ : il écrira)"),
    ("shin", "ش", "Shîn", "شين", "ch comme chat", "Comme sîn avec trois points au-dessus.",
     "شَمْس", "shams", "soleil", "ch", "racine",
     "Simple consonne de racine, comme dans شُكْر « remerciement »"),
    ("sad", "ص", "Sâd", "صاد", "s emphatique (s « lourd », bouche arrondie)",
     "Un « s » prononcé avec la langue plaquée vers le haut : le son devient grave.",
     "صَبَاح", "sabâh", "matin", "s2", "racine",
     "Simple consonne de racine, comme dans صَلَاة « prière »"),
    ("dad", "ض", "Dâd", "ضاد", "d emphatique (d « lourd »)",
     "Le son qui a donné à l'arabe son surnom : « la langue du dâd ».",
     "ضَيْف", "dayf", "invité", "d2", "racine",
     "Simple consonne de racine, comme dans ضَيْف « invité »"),
    ("ta2", "ط", "Tâ (lourd)", "طاء", "t emphatique (t « lourd »)", "Un « t » grave, comme sâd mais avec la langue qui frappe.",
     "طَرِيق", "tarîq", "route", "t2", "racine",
     "Simple consonne de racine, comme dans طَالِب « étudiant »"),
    ("za", "ظ", "Zâ (lourd)", "ظاء", "dh emphatique (dh « lourd »)", "Un « dh » grave : langue entre les dents, bouche arrondie.",
     "ظُهْر", "zuhr", "midi", "th2", "racine",
     "Simple consonne de racine, comme dans ظُهْر « midi »"),
    ("ayn", "ع", "Aïn", "عين", "son guttural : la gorge se serre (aucun équivalent en français)",
     "Imagine que tu avales doucement : la gorge se contracte.",
     "عَيْن", "ayn", "œil", "a", "prep",
     "Commence les prépositions عَلَى « sur » et عَنْ « à propos de »"),
    ("ghayn", "غ", "Ghayn", "غين", "gh (comme le « r » grasseyé du français)", "Comme aïn avec un point au-dessus.",
     "غَيْم", "ghaym", "nuage", "r2", "neg",
     "Commence غَيْر « autre que, sans » : exclut ou nie (غَيْر مُسْلِم : non musulman)"),
    ("fa", "ف", "Fâ", "فاء", "f comme fleur", "Une tête ronde avec un point au-dessus.",
     "فِيل", "fîl", "éléphant", "f", "conj",
     "Conjonction collée au mot : فَ « alors, donc » ; sert aussi dans فِي « dans »"),
    ("qaf", "ق", "Qâf", "قاف", "q (un « k » tout au fond de la gorge)", "Comme fâ mais deux points et une coupe profonde.",
     "قَمَر", "qamar", "lune", "k2", "particule",
     "Commence قَدْ, particule placée devant le passé : « déjà, certes »"),
    ("kaf", "ك", "Kâf", "كاف", "k comme kilo", "Elle porte un petit signe en forme de « hamza » dans son corps.",
     "كِتَاب", "kitâb", "livre", "k", "suffixe",
     "Suffixe « ton / ta » (كِتَابُكَ : ton livre) ; préposition « comme » (كَ)"),
    ("lam", "ل", "Lâm", "لام", "l comme lune", "Une haute tige verticale.",
     "لَيْل", "layl", "nuit", "l", "article",
     "Forme l'article « le / la » (ال) et la préposition لِ « pour, à » (لِلَّه : pour Allah)"),
    ("mim", "م", "Mîm", "ميم", "m comme mer", "Une petite boucle fermée.",
     "مَاء", "mâ'", "eau", "m", "mixte",
     "Commence مِنْ « de, depuis » et forme les noms d'agent (مُعَلِّم : enseignant)"),
    ("nun", "ن", "Nûn", "نون", "n comme nuit", "Une coupe avec un point au-dessus.",
     "نُور", "nûr", "lumière", "n", "prefixe2",
     "Préfixe du présent pour « nous » (نَكْتُبُ : nous écrivons) et marque du pluriel (مُسْلِمُونَ)"),
    ("ha2", "ه", "Hâ (léger)", "هاء", "h léger (comme dans « hop »)", "Un souffle doux, sans frottement dans la gorge.",
     "هِلَال", "hilâl", "croissant", "h2", "suffixe2",
     "Pronom suffixe « son, sa, lui » (كِتَابُهُ : son livre)"),
    ("waw", "و", "Wâw", "واو", "w comme « ouate » (ou long : ou)", "Une boucle et une queue ; ne se lie pas à la suivante.",
     "وَرْدَة", "warda", "rose", "w", "conj2",
     "Conjonction « et » collée au mot (وَ), et allonge le son « ou »"),
    ("ya", "ي", "Yâ", "ياء", "y comme yaourt (ou i long)", "Deux points en dessous, queue qui revient en arrière.",
     "يَد", "yad", "main", "y", "prefixe3",
     "Préfixe du présent pour « il » (يَكْتُبُ : il écrit) et allonge le son « i »"),
    ("hamza", "ء", "Hamza", "همزة", "coup de glotte (petite pause avant la voyelle)", "Un petit « ع » : comme l'arrêt entre « ça » et « a » dans « ça a ».",
     "سَمَاء", "samâ'", "ciel", "a", "voyelle2",
     "Marque une coupure brève de la voix ; se pose sur alif, wâw ou yâ (أ ؤ ئ)"),
    ("tam", "ة", "Tâ marbûta", "تاء مربوطة", "a (ou « at » devant un mot suivant)", "Un « h » avec deux points : elle ne se trouve qu'en fin de mot.",
     "مَدْرَسَة", "madrasa", "école", "a", "fem",
     "Marque du féminin à la fin d'un nom (مَدْرَسَة : école, طَالِبَة : étudiante)"),
]

NO_JOIN = {"alif", "dal", "dhal", "ra", "zay", "waw", "hamza", "tam"}


def _forms(c, letter_id):
    if arabic_reshaper is None:
        return (c, c, c, c)
    try:
        r = arabic_reshaper.reshape
        iso, ini, med, fin = r(c), r(c + "ب")[0], r("ب" + c + "ب")[1], r("ب" + c)[1]
        if letter_id in ("hamza",):
            return (iso, iso, iso, iso)
        return (iso, ini, med, fin)
    except Exception:
        return (c, c, c, c)


LETTERS = []
for (lid, ch, name, name_ar, phon, tip, ex, ex_tr, ex_fr, fam, kind, role) in RAW:
    LETTERS.append({"id": lid, "ch": ch, "name": name, "name_ar": name_ar, "phon": phon, "tip": tip,
                    "ex": ex, "ex_tr": ex_tr, "ex_fr": ex_fr, "fam": fam, "kind": kind, "role": role,
                    "forms": _forms(ch, lid), "joins": lid not in NO_JOIN})
BY_ID = {l["id"]: l for l in LETTERS}

GROUPS = [
    ("Premiers pas", "Alif, Bâ, Tâ", ["alif", "ba", "ta"], "#e0a030"),
    ("Les points au-dessus", "Thâ, Jîm, Hâ (gorge)", ["tha", "jim", "ha"], "#d9822b"),
    ("Sons de la gorge", "Khâ, Dâl, Dhâl", ["kha", "dal", "dhal"], "#c94f7c"),
    ("Autour du R", "Râ, Zây, Sîn", ["ra", "zay", "sin"], "#8e5bd6"),
    ("Chuintantes et lourdes", "Shîn, Sâd, Dâd", ["shin", "sad", "dad"], "#4a6fd1"),
    ("Les lettres lourdes", "Tâ (lourd), Zâ (lourd), Aïn", ["ta2", "za", "ayn"], "#3aa0a8"),
    ("Gorge et langue", "Ghayn, Fâ, Qâf", ["ghayn", "fa", "qaf"], "#2f9e8a"),
    ("Mots-outils", "Kâf, Lâm, Mîm", ["kaf", "lam", "mim"], "#6c8f3a"),
    ("Pronoms et liaisons", "Nûn, Hâ, Wâw", ["nun", "ha2", "waw"], "#a8613a"),
    ("Les dernières", "Yâ, Hamza, Tâ marbûta", ["ya", "hamza", "tam"], "#8a4a73"),
]

SRC = "Alphabet arabe (arabe littéraire standard)"


def _qid(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:10]


def _pick(pool, n, rnd):
    pool = list(pool)
    rnd.shuffle(pool)
    return pool[:n]


def make_questions(group_ids, seed):
    rnd = random.Random(seed)
    out = []
    for lid in group_ids:
        L = BY_ID[lid]
        others = [o for o in LETTERS if o["id"] != lid]
        # 1) glyphe -> nom
        names = [L["name"]] + [o["name"] for o in _pick(others, 3, rnd)]
        out.append({"q": f"Comment s'appelle cette lettre ? ({L['name_ar']})",
                    "big": L["ch"], "audio": lid, "opts": names,
                    "expl": f"C'est la lettre {L['name']}. {L['tip']}", "src": SRC})
        # 2) glyphe -> son
        far = [o for o in others if o["fam"] != L["fam"]]
        phons = [L["phon"]] + [o["phon"] for o in _pick(far, 3, rnd)]
        out.append({"q": f"Quel son fait la lettre {L['name']} ?", "big": L["ch"], "audio": lid, "opts": phons,
                    "expl": f"{L['name']} : {L['phon']}. Exemple : {L['ex_tr']} ({L['ex_fr']}).",
                    "src": SRC, "ex": L["ex"]})
        # 3) à quoi sert la lettre dans les phrases
        diff = [o for o in others if o["kind"] != L["kind"]]
        rnd.shuffle(diff)
        chosen, kinds = [], set()
        for o in diff:
            if o["kind"] not in kinds:
                kinds.add(o["kind"])
                chosen.append(o)
            if len(chosen) == 3:
                break
        roles = [L["role"]] + [o["role"] for o in chosen]
        out.append({"q": f"À quoi sert la lettre {L['name']} dans les phrases arabes ?", "big": L["ch"],
                    "opts": roles,
                    "expl": f"{L['role']}. Mot d'exemple : {L['ex_tr']} = {L['ex_fr']}.",
                    "src": SRC, "ex": L["ex"]})
    for q in out:
        q["id"] = _qid(q["q"])
    return out


def build_lessons():
    lessons = []
    for i, (title, sub, ids, color) in enumerate(GROUPS):
        qs = make_questions(ids, 100 + i)
        chapter = {"id": f"ar{i + 1}", "title": f"Arabe · {title}", "sub": sub, "color": color}
        for q in qs:
            q["chapter_title"] = chapter["title"]
        lessons.append({"id": f"ar-{i + 1}", "kind": "arabic", "chapter": chapter, "part": i + 1,
                        "questions": qs, "letters": [BY_ID[x] for x in ids], "first": i == 0})
    return lessons
