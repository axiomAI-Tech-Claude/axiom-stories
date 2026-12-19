# axiom-stories

Robot de publication des stories Instagram de @axi0m.ai.

- `queue/` : Claude y dépose une story sequence approuvée (images + `manifest.json`). Le robot la publie tout de suite, puis supprime les images et efface l'historique.
- `results/` : le résultat de chaque publication et du renouvellement de la clé. Claude le lit et crée une alerte Google Calendar en cas d'erreur.
- Secrets requis (Settings → Secrets and variables → Actions) : `IG_TOKEN`, `IG_USER_ID`, `GH_PAT`.
