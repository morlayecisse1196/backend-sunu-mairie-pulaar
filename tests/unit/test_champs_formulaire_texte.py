"""
Un champ de formulaire est toujours du texte.

Régression : `parents_maries` est un slot booléen. Recopié tel quel dans
`champs.valeur`, il arrivait en `true` côté web, où le panneau formulaire
appelle `.trim()` dessus — l'ouverture de la pièce « Livret de famille »
faisait tomber toute la page dossier du consultant.
"""
import pytest

from dialogue_engine import construire_champs_formulaire


def _valeur(champs, nom):
    return next(c["valeur"] for c in champs if c["nom"] == nom)


@pytest.mark.parametrize("type_document", ["livret_famille", "certificat_mariage"])
@pytest.mark.parametrize("brut,attendu", [(True, "oui"), (False, "non")])
def test_un_slot_booleen_devient_du_texte(type_document, brut, attendu):
    champs = construire_champs_formulaire(type_document, {"parents_maries": brut})
    assert _valeur(champs, "parentsMaries") == attendu


def test_aucun_champ_ne_vaut_autre_chose_que_du_texte_ou_rien():
    champs = construire_champs_formulaire(
        "livret_famille", {"parents_maries": False}
    ) + construire_champs_formulaire(
        "certificat_naissance",
        {"date_naissance_enfant": "2020-01-02", "sexe_enfant": "M"},
    )
    for c in champs:
        assert c["valeur"] is None or isinstance(c["valeur"], str), c


def test_un_champ_rempli_reste_marque_dialogue():
    # `False` ne doit pas être confondu avec « pas de valeur » : le citoyen a
    # bien répondu « non ».
    champs = construire_champs_formulaire("livret_famille", {"parents_maries": False})
    source = next(c["source"] for c in champs if c["nom"] == "parentsMaries")
    assert source == "dialogue"
    assert next(c["source"] for c in champs if c["nom"] == "dateMariage") == "manuel"


def test_une_vraie_chaine_est_laissee_intacte():
    champs = construire_champs_formulaire(
        "certificat_naissance", {"date_naissance_enfant": "2020-01-02"}
    )
    assert _valeur(champs, "dateNaissance") == "2020-01-02"
