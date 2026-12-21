# -*- coding: utf-8 -*-
"""Jeu « Halal, Haram, Makrouh ou Mubah ? » : actes, statut, explication et source."""
import hashlib
import random

STATUS = {
    "halal": "Halal",
    "haram": "Haram",
    "makrouh": "Makrouh",
    "mubah": "Mubah",
}
ORDER = ["halal", "haram", "makrouh", "mubah"]
HINTS = {
    "halal": "Permis, voire recommandé",
    "haram": "Interdit",
    "makrouh": "Déconseillé",
    "mubah": "Neutre, libre choix",
}
INTRO = ("Halal : explicitement permis (ou louable). Haram : interdit. Makrouh : déconseillé sans être interdit. "
         "Mubah : acte neutre, ni récompensé ni blâmé. Les avis des écoles peuvent varier sur certains points : "
         "quand c'est le cas, la réponse suit l'avis majoritaire et l'explication le précise.")

SRC_ALCOOL = "Coran 5:90-91 ; hadith : « Tout enivrant est interdit » (Muslim 2003)"

ITEMS = [
    ("Manger de la viande de porc", "haram", "Le porc est cité parmi les aliments interdits, avec la charogne et le sang.", "Coran 2:173 et 5:3"),
    ("Boire de l'alcool (vin, bière, spiritueux)", "haram", "Le vin et tout ce qui enivre sont interdits, quelle que soit la quantité qui enivre.", SRC_ALCOOL),
    ("Prêter de l'argent en exigeant un intérêt (riba)", "haram", "Allah a permis la vente et interdit le riba (l'usure).", "Coran 2:275"),
    ("Médire d'un frère absent (ghiba)", "haram", "Le Coran compare la médisance au fait de manger la chair de son frère mort.", "Coran 49:12 ; Muslim 2589"),
    ("Voler le bien d'autrui", "haram", "Le vol est interdit et sanctionné dans la loi islamique.", "Coran 5:38"),
    ("Dévorer injustement les biens d'un orphelin", "haram", "Ceux qui le font « avalent du feu dans leur ventre », dit le Coran.", "Coran 4:10"),
    ("Jouer de l'argent aux jeux de hasard (casino, loto)", "haram", "Le maysir, jeu de hasard, est cité avec le vin parmi les actes d'une souillure.", "Coran 5:90"),
    ("Dire « ouf ! » à ses parents ou les rudoyer", "haram", "Même le plus petit mot de mépris envers les parents est interdit : on leur parle avec égards.", "Coran 17:23"),
    ("Manger la viande d'un animal trouvé mort", "haram", "La charogne est interdite, à l'exception du poisson et des sauterelles selon les hadiths.", "Coran 2:173 ; Ibn Majah 3218"),
    ("Mentir à quelqu'un pour le tromper", "haram", "Le mensonge mène à la turpitude, prévient le Prophète ﷺ. Seules des exceptions précises existent (réconcilier deux personnes par exemple).", "Bukhari 6094 ; Muslim 2607"),
    ("Pour un homme, porter de la soie pure", "haram", "Selon l'avis majoritaire, la soie pure est interdite aux hommes et permise aux femmes.", "Bukhari 5835"),
    ("Se faire tatouer par choix esthétique", "haram", "Le Prophète ﷺ a maudit celle qui tatoue et celle qui se fait tatouer ; la majorité des savants le considèrent interdit.", "Bukhari 5937"),

    ("Manger de l'ail ou de l'oignon crus juste avant d'aller à la mosquée", "makrouh", "Le Prophète ﷺ a demandé de s'éloigner de la mosquée à cause de l'odeur ; les savants y voient un acte déconseillé, pas un péché.", "Bukhari 855 ; Muslim 564"),
    ("Souffler dans son verre en buvant", "makrouh", "Le Prophète ﷺ a demandé de ne pas respirer dans le récipient ; la majorité y voit un acte déconseillé.", "Tirmidhi 1888 ; Bukhari 153"),
    ("Jeûner uniquement le vendredi, sans jeûner le jeudi ou le samedi", "makrouh", "Le Prophète ﷺ a déconseillé d'isoler le vendredi pour le jeûne ; la majorité parle de makrouh.", "Bukhari 1985 ; Muslim 1144"),
    ("Gaspiller l'eau des ablutions en la laissant couler sans besoin", "makrouh", "Le Coran interdit l'excès ; les savants jugent le gaspillage lors des ablutions déconseillé.", "Coran 7:31 ; avis des savants"),
    ("Prier en se retenant d'aller aux toilettes", "makrouh", "Le Prophète ﷺ a dit qu'il n'y a pas de prière en retenant ses besoins : les savants la jugent déconseillée.", "Muslim 560"),
    ("Bavarder longtemps de choses futiles après la prière d'Isha", "makrouh", "Le Prophète ﷺ n'aimait pas dormir avant Isha ni discuter longuement après, par souci de la prière de l'aube.", "Bukhari 568"),

    ("Manger du poisson et des produits de la mer", "halal", "Le gibier de mer est expressément permis.", "Coran 5:96"),
    ("Acheter et vendre honnêtement (le commerce licite)", "halal", "Allah a permis la vente.", "Coran 2:275"),
    ("Se marier selon les règles de l'islam", "halal", "Le mariage est permis et encouragé.", "Coran 4:3 ; Bukhari 5066"),
    ("Manger la viande d'un animal licite abattu selon le rite", "halal", "On mentionne le nom d'Allah à l'abattage ; la viande d'un animal licite est permise.", "Coran 6:118 ; 5:4"),
    ("Manger la nourriture des gens du Livre (juifs et chrétiens) si elle est licite en elle-même", "halal", "Le Coran déclare leur nourriture permise.", "Coran 5:5"),
    ("Manger du miel", "halal", "Le Coran le décrit comme une guérison pour les gens.", "Coran 16:69"),
    ("Boire le lait des animaux", "halal", "Le lait est cité comme une boisson pure, agréable à ceux qui le boivent.", "Coran 16:66"),

    ("Choisir librement la couleur d'un vêtement permis", "mubah", "Aucun texte n'impose ni ne déconseille une couleur en particulier : c'est un choix libre.", "Principe : l'origine des choses est la permission (al-asl fil-ashya' al-ibaha)"),
    ("Faire un footing ou nager pour se détendre", "mubah", "Le sport en lui-même est neutre ; une bonne intention peut le rendre méritoire.", "Principe de la permission d'origine"),
    ("Voyager en train ou en avion pour ses loisirs", "mubah", "Un déplacement permis, sans texte qui le recommande ni le déconseille.", "Principe de la permission d'origine"),
    ("Jardiner et faire pousser des légumes", "mubah", "Une activité neutre par défaut ; elle devient louable si l'on partage ou nourrit ses proches (Muslim 1553).", "Principe de la permission d'origine"),
    ("Choisir librement entre deux plats permis au repas", "mubah", "Le choix entre deux aliments licites est laissé à chacun.", "Principe de la permission d'origine"),
    ("Se promener le soir pour prendre l'air", "mubah", "Un acte du quotidien, ni recommandé ni déconseillé en soi.", "Principe de la permission d'origine"),
    ("Prendre une douche chaude ou froide, selon l'envie", "mubah", "La température de l'eau est un choix libre.", "Principe de la permission d'origine"),
]


def _qid(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:10]


def question_for(item):
    text, key, expl, src = item
    others = [STATUS[k] for k in ORDER if k != key]
    q = {"q": f"Quel est le statut de cet acte : « {text} » ?", "opts": [STATUS[key]] + others,
         "expl": f"{STATUS[key]} : {expl}", "src": src, "status_key": key, "status_text": text,
         "chapter_title": "Jeu : Halal, Haram, Makrouh, Mubah"}
    q["id"] = _qid(q["q"])
    return q


QUESTIONS = [question_for(i) for i in ITEMS]


def draw_round(n=10, seed=None):
    """Tirage équilibré : au moins deux actes de chaque statut."""
    rnd = random.Random(seed)
    by = {k: [q for q in QUESTIONS if q["status_key"] == k] for k in ORDER}
    pick = []
    for k in ORDER:
        pick += rnd.sample(by[k], 2)
    rest = [q for q in QUESTIONS if q not in pick]
    pick += rnd.sample(rest, max(0, n - len(pick)))
    rnd.shuffle(pick)
    return pick
