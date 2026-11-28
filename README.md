# SUNU-MAIRIE — serveur

Agent vocal en pulaar pour les démarches d'état civil sénégalaises.
Ce dépôt contient le serveur : dialogue, reconnaissance et synthèse vocales,
constitution du dossier, génération de l'acte signé.

Mémoire de Master — Morlaye CISSÉ.

Les deux autres dépôts du projet :
[application mobile](https://github.com/morlayecisse1196/mobile-sunu-langue) ·
[espace consultant et administrateur](https://github.com/morlayecisse1196/web-sonu-langeu)

---

## Ce que fait le serveur

Le citoyen parle en pulaar à son téléphone. L'agent lui répond, puis — s'il
s'agit d'une démarche que la mairie sait traiter en ligne — l'accompagne
question par question jusqu'au dossier complet, pièces photographiées
comprises. Le consultant de la mairie vérifie ce dossier depuis le web, et
génère l'acte officiel.

Deux modes, et une bascule entre les deux :

- **Mode information** — l'agent répond à partir de fiches de démarches
  stockées en base, retrouvées par recherche sémantique (pgvector). Il
  n'invente rien : ce qu'il n'a pas lu, il ne le dit pas.
- **Mode administratif** — la séquence des questions, des pièces et des
  conditions est lue en base, pas décidée par le modèle. Celui-ci ne sert
  qu'à extraire une valeur de la phrase du citoyen.

## Les choix qui structurent le code

**Une traduction non relue n'est jamais prononcée.** Chaque phrase pulaar
porte en base un drapeau `pulaar_valide`. Tant qu'un locuteur ne l'a pas
relue, l'agent lit le français et passe par le traducteur. C'est l'invariant
le plus contraignant du projet, et celui qui protège le citoyen d'un
contresens administratif.

**Le dialogue administratif ne passe pas par le modèle.** Un modèle de langue
qui décide seul quelles questions poser, dans quel ordre, et quand un dossier
est complet, n'est pas auditable. Ici la séquence vient des tables
`demarche_champs`, `demarche_documents` et `demarche_cas`, modifiables depuis
l'interface d'administration.

**Les conditions se lisent.** Elles sont écrites dans un petit langage conçu
pour être compris par un officier d'état civil autant que par le moteur
(`services/conditions.py`), et évaluées sur **trois valeurs** : un champ pas
encore renseigné rend la condition *indéterminée*, pas fausse. Sans cette
distinction, une pièce conditionnée par une question jamais posée aurait été
écartée avant qu'on y arrive.

**Deux phases par tour.** Comprendre, puis parler. La première n'est pas
interruptible, la seconde l'est : le citoyen peut couper l'agent sans perdre
ce qu'il vient de dire.

## Architecture

```
main.py              API HTTP et WebSocket (/ws/v2)
temps_reel/          le tour de dialogue : audio, moteur, parole, intentions
slot_controller.py   la collecte : un champ à la fois, validé
services/            démarches, conditions, RAG, pulaar, phrases, gabarits…
routers/             consultant, administration, atelier pulaar
document_generator.py  l'acte officiel : XML validé par XSD, puis PDF
migrations/          le schéma, par migrations numérotées
tests/               1 265 tests unitaires, sans réseau
```

Modèles externes : Whisper affiné sur le pulaar et MMS-TTS, hébergés en
Spaces Hugging Face ; NLLB-200 affiné français → pulaar pour les phrases non
encore relues.

## Démarrer

```bash
python -m venv venv
venv/Scripts/pip install -r requirements.txt   # venv/bin/pip sous Linux
cp .env.example .env                           # puis renseigner les clés
venv/Scripts/python -m uvicorn main:app --reload
```

Les tests ne demandent ni réseau ni base :

```bash
venv/Scripts/python -m pytest
```

Les scripts `scripts/` et `evaluation/` sont des outils d'exploitation et de
mesure, pas des dépendances du serveur. `deploiement/VPS.md` décrit la mise en
production. `README-MISE-A-JOUR-APP/` contient la spécification fonctionnelle
et le schéma XSD de l'acte, référencé par le générateur de documents.
