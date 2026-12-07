# Genesis V2 — Étape 2 : dimensions configurables

Travail réalisé dans `C:\Users\LENOVO\OneDrive\Desktop\Genesis3`, sur
`feat/v2-world-expansion`. Aucun changement de branche ni merge.
Les sources et résultats de la Phase 2.5 restent en place.

## Périmètre

Cette étape raccorde les dimensions du monde de Python au rendu. Elle ne constitue
pas encore la diversification des habitats ni l'optimisation du rendu par secteurs.

| Profil | Grille à 5 m | Secteurs logiques de 100 m | Population initiale |
|---|---|---|---|
| 200 m | 40 × 40 | 4 | 10 biches |
| 500 m | 100 × 100 | 25 | 10 biches |
| 1 000 m | 200 × 200 | 100 | 10 biches |

`SimulationConfig.for_world_profile(200/500/1000)` sélectionne un profil.
Les champs `world_width_m` et `world_length_m` permettent également un rectangle
dont les dimensions sont divisibles par les cellules et les secteurs. La résolution
écologique reste obligatoirement de 5 m. Les coordonnées restent centrées autour
de zéro, avec les bornes supérieures exclues pour l'indexation des cellules.

`config.sectors()` expose des couples de slices NumPy, dans l'ordre des lignes,
sans copie ni grille parallèle. Le moteur continue de mettre à jour la grille
globale et toutes les biches. Aucun secteur n'est activé ou désactivé par la caméra.
La navigation A* utilise toujours la grille globale, donc franchit les frontières
des secteurs sans nouvelle règle de déplacement.

## Lancement

Le profil par défaut reste **200 m**. Pour sélectionner explicitement 1 000 m dans
un nouveau terminal PowerShell, depuis la racine du projet :

```powershell
$env:GENESIS_WORLD_SIZE_M = '1000'
.venv\Scripts\python.exe -m uvicorn genesis.main:app --host 127.0.0.1 --port 8000
```

Utiliser `200` ou `500` pour les autres profils. La variable est lue au démarrage
du serveur, pas à chaque tick. Ne pas lancer une seconde instance sur le port
d'une simulation déjà en cours. Aucun serveur utilisateur n'a été arrêté pour
changer de profil pendant cette validation.

Le frontend Vite écoute normalement sur le port 5173. Sa connexion WebSocket
utilise désormais le port 8000 par défaut, comme le backend ci-dessus ;
`VITE_WS_PORT` permet une surcharge. Le proxy Vite `/ws` cible également 8000.

## Compatibilité et règles conservées

- Anciennes sauvegardes sans dimensions : valeurs historiques 200 × 200 m.
- Sérialisation de la configuration historique inchangée pour conserver les
  empreintes canoniques V1. Les profils étendus enregistrent leurs dimensions.
- Restauration de la géographie à partir de la configuration sauvegardée.
- Les trois plans d'eau gardent leurs coordonnées et leurs contours. Ils ne sont
  ni agrandis ni dupliqués. La nouvelle enveloppe doit contenir la géographie source.
- Biomasse, humidité, fertilité, météo, physiologie, perception et cadences gardent
  leurs formules actuelles. L'agrandissement modifie naturellement les distances,
  les ressources totales et les positions de départ possibles.
- Protocole réseau inchangé : `width`, `height`, `cellSizeM`, `minX`, `minZ` suffisent.
  Les tableaux sont validés contre `width × height`, et les anciens messages restent
  acceptés. Le store transmet cette géométrie à la scène et la conserve entre les
  messages compacts. Il refuse les mises à jour spatiales périmées.
- Terrain, texture écologique, indexation de végétation et caméra utilisent la
  géométrie reçue. Le chargement asynchrone des assets conserve les dimensions.
  Le bruit de relief conserve son échelle historique en mètres.

## Limites délibérées

La génération géographique scalaire, A*, la perception globale et les messages
JSON complets ne sont pas optimisés ici. La génération à 40 000 cellules reste
coûteuse. Le terrain graphique reste un seul maillage ; aucun streaming graphique
ou nouveau LOD n'est introduit. Les nombres de modèles végétaux restent les budgets
historiques, répartis sur la nouvelle surface : la densité visuelle diminue donc
sur les grands profils. Cela ne réduit pas la biomasse simulée.

La survie à long terme sur les grands profils n'est pas validée : trois points
d'eau concentrés dans la zone historique ne garantissent pas un écosystème viable
sur 100 hectares. Aucune adaptation biologique ou redistribution d'eau n'est faite
implicitement pour compenser ce risque.

## Validation

Environnement local : Python 3.10.6, NumPy 2.2.6, Vite 8.4.1, Vitest 5.1.2.
Les tests ont été exécutés avec le serveur et le navigateur présents : leurs durées
ne constituent pas un benchmark isolé comparable à la caractérisation V1.

- `.venv\Scripts\python.exe -m pytest --ignore=tests/test_world_dimensions.py -q` :
  **226 réussis**, 7 exclus par les marqueurs habituels, 390,76 s.
- Application et configuration réexécutées après modification du démarrage :
  **19 réussis**, 39,04 s.
- `.venv\Scripts\python.exe -m pytest tests/test_world_dimensions.py -q` :
  **15 réussis**, 767,29 s. Total des tests backend distincts : **241 réussis**.
  Cette durée couvre les trois générations et les simulations de contrôle ;
  elle ne mesure pas séparément le coût de génération du profil 1 000 m.
- `npm.cmd test -- --run` : **104 réussis**, 20 fichiers, 8,79 s.
- `npm.cmd run build` : compilation TypeScript et bundle réussis.
- Navigateur réel à `localhost:5173` : connexion active, 10 biches vivantes affichées,
  aucune erreur JavaScript. Essai isolé de `SceneManager` avec un état synthétique
  de 40 000 cellules : rendu WebGL 640 × 400, contexte conservé. Ce test n'est pas
  une mesure de FPS et n'est pas une connexion réseau à un backend de 1 000 m.
- Avertissements observés : dépréciations des dépendances Python, bundle supérieur
  à 500 kB et avertissements de précision du compilateur de shaders Three.js.

Les tests dédiés vérifient la partition complète et sans chevauchement des secteurs,
les coordonnées des bords, les profils 200/500/1 000 m, un trajet traversant le monde,
et une sauvegarde au tick 101 suivie de 1 000 ticks identiques en exécution continue
et restaurée. Les empreintes historiques sont comparées à l'initialisation (graine 7)
et après 24 000 ticks (graines 7 et 42), sans retirer de champs du calcul du hash.
Les trois empreintes correspondent exactement aux références de
`docs/v2/v1-characterization.md`.
Les tests longs de 30 et 90 jours restent disponibles ; ils ne sont pas relancés
pour cette modification de géométrie. Leur campagne multi-graines sur les grands
territoires reste nécessaire avant de conclure à leur équilibre écologique.

## Fichiers et état Git final

- Backend : `simulation/config.py`, `simulation/world.py`, `modules/geography.py`,
  `main.py` sous `backend/genesis`.
- Frontend : protocole et store `ecosystem.ts`, `SceneManager.ts`, `Terrain.ts`,
  `Vegetation.ts`, `VegetationLayout.ts` et leurs tests concernés.
- Nouveau test backend : `tests/test_world_dimensions.py`.
- Rapport : ce document. Traces de navigateur : `.playwright-mcp/`.

Branche conservée : `feat/v2-world-expansion`. À la validation de l'étape,
les modifications étaient non committées. L'utilisateur a ensuite autorisé le
commit et la publication de cette branche, correction du port WebSocket comprise.
Les traces temporaires de navigateur sont conservées localement hors commit.
`git diff --check` ne relève aucune erreur.
Aucune modification dans `backend/tools` ou `docs/phase25`.
