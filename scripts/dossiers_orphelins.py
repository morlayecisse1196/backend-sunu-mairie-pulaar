"""
Les dossiers que personne ne voit — diagnostic, puis rattachement.

POURQUOI CE SCRIPT EXISTE

La liste du consultant filtre strictement sur `commune_id`. C'est voulu : un
agent de Dakar n'a rien à faire dans les dossiers de Ross-Béthio. Mais deux
situations font disparaître un dossier de TOUS les écrans à la fois, sans que
rien ne le signale :

  * `commune_id` est NULL — le profil du citoyen n'avait pas de commune, ou en
    portait une absente de la table `communes`. `resoudre_commune_id` renvoie
    alors None sans rien dire ;
  * la commune existe, mais aucun consultant ne lui est rattaché. Le dossier
    est bien rangé, et personne ne le regarde.

Dans les deux cas le citoyen a parlé, répondu à toutes les questions, et
attend une réponse qui ne viendra jamais. Constaté le 2026-11-23 : 14 dossiers
sans commune, et un dossier abouti (SM-2026-469548) dans une commune sans
consultant.

USAGE

    venv/bin/python scripts/dossiers_orphelins.py
        Ne touche à rien. Dit ce qui est invisible, et pourquoi.

    venv/bin/python scripts/dossiers_orphelins.py --rattacher "Ross-Béthio"
        Donne cette commune aux dossiers qui n'en ont pas. Demande confirmation
        et n'écrit qu'après un « oui » tapé en entier.

Le rattachement est un choix HUMAIN : rien ne permet de deviner depuis la base
où un citoyen voulait déposer sa demande. Le script ne décide donc jamais seul.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv

load_dotenv()

from supabase_client import get_supabase_client  # noqa: E402

#: Statuts qui attendent une action du consultant. Un dossier `en_cours` est
#: encore dans les mains du citoyen : son invisibilité n'est pas (encore) un
#: problème, mais elle le deviendra dès qu'il aura fini.
STATUTS_CHEZ_LE_CONSULTANT = ("recu", "en_traitement", "bloque")


def inventaire(client):
    communes = {c["id"]: c["nom"] for c in client.table("communes").select("id, nom").execute().data}
    profils = client.table("profiles").select("role, commune").eq("role", "consultant").execute().data
    couvertes = {(p.get("commune") or "").strip().lower() for p in profils}
    dossiers = (client.table("dossiers")
                .select("id, numero_suivi, statut, type_demarche, commune_id, created_at")
                .execute().data)
    return communes, couvertes, dossiers


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--rattacher", metavar="COMMUNE",
                           help="donne cette commune aux dossiers qui n'en ont pas")
    arguments = analyseur.parse_args()

    client = get_supabase_client()
    communes, couvertes, dossiers = inventaire(client)

    sans_commune = [d for d in dossiers if not d.get("commune_id")]
    sans_consultant = [d for d in dossiers
                       if d.get("commune_id")
                       and communes.get(d["commune_id"], "").strip().lower() not in couvertes]

    print("=" * 72)
    print("  %d dossiers au total, %d communes, %d couvertes par un consultant"
          % (len(dossiers), len(communes), len(couvertes & {n.strip().lower() for n in communes.values()})))
    print("=" * 72)

    print("\n--- Communes et couverture ---")
    for identifiant, nom in sorted(communes.items(), key=lambda x: x[1]):
        marque = "consultant" if nom.strip().lower() in couvertes else "PERSONNE"
        combien = sum(1 for d in dossiers if d.get("commune_id") == identifiant)
        print("  %-18s %-12s %3d dossiers" % (nom, marque, combien))

    def detailler(titre, lot, explication):
        print("\n--- %s : %d ---" % (titre, len(lot)))
        if not lot:
            return
        print("  %s" % explication)
        attendent = [d for d in lot if d["statut"] in STATUTS_CHEZ_LE_CONSULTANT]
        for statut, combien in Counter(d["statut"] for d in lot).most_common():
            urgence = "  <<< attend le consultant" if statut in STATUTS_CHEZ_LE_CONSULTANT else ""
            print("    %-32s %3d%s" % (statut, combien, urgence))
        if attendent:
            print("\n  Ceux qui attendent vraiment :")
            for d in sorted(attendent, key=lambda x: x.get("created_at") or ""):
                print("    %-18s %-14s %-22s %s"
                      % (d.get("numero_suivi") or "(sans numéro)", d["statut"],
                         d.get("type_demarche"), (d.get("created_at") or "")[:16]))

    detailler("Dossiers SANS COMMUNE", sans_commune,
              "Invisibles pour tous les consultants : la liste filtre sur commune_id.")
    detailler("Dossiers dans une commune SANS CONSULTANT", sans_consultant,
              "Bien rangés, mais aucun compte ne les a dans sa liste.")

    if not arguments.rattacher:
        if sans_commune:
            print("\nPour leur donner une commune :")
            print('  venv/bin/python scripts/dossiers_orphelins.py --rattacher "Nom de la commune"')
        if sans_consultant:
            print("\nPour les dossiers sans consultant, créez le compte depuis l'écran")
            print("  Administration > Consultants, en choisissant la commune concernée.")
        return 0

    cible = arguments.rattacher.strip()
    trouvee = [(i, n) for i, n in communes.items() if n.strip().lower() == cible.lower()]
    if not trouvee:
        print("\nCommune inconnue : %r. Connues : %s"
              % (cible, ", ".join(sorted(communes.values()))))
        return 1
    identifiant, nom = trouvee[0]
    if nom.strip().lower() not in couvertes:
        print("\n⚠️  %s n'a elle-même aucun consultant : les dossiers resteraient invisibles."
              % nom)
    if not sans_commune:
        print("\nAucun dossier sans commune. Rien à faire.")
        return 0

    print("\n%d dossiers vont être rattachés à « %s »." % (len(sans_commune), nom))
    reponse = input("Tapez oui pour écrire, n'importe quoi d'autre pour annuler : ").strip().lower()
    if reponse != "oui":
        print("Annulé. Rien n'a été écrit.")
        return 0

    for dossier in sans_commune:
        client.table("dossiers").update({"commune_id": identifiant}).eq("id", dossier["id"]).execute()
    print("%d dossiers rattachés à « %s »." % (len(sans_commune), nom))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
