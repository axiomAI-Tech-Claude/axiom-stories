# Générateur de slides (stories Axi0m)

`python3 tools/render_slide.py spec.json sortie.jpg` crée une slide 1080x1920 selon le SOP visuel :
texte blanc sur bandes noires, police Playfair Display, mots `*jaunes*` ou `_rouges_`,
`"underline": true` pour souligner les mots jaunes en rouge, captures avec coins arrondis,
flèche courbe (`"arrows": [{"from_block": 1, "to_capture": 0}]`), zone sûre en haut et en bas.

Exemple de spec :
{"photo": "photo.jpg", "blocks": [{"text": "...", "anchor": "top-left", "size": 40, "y": 300, "width": 780}],
 "captures": [{"path": "capture.png", "x": 250, "y": 900, "width": 600}]}

Police : Playfair Display (licence SIL Open Font License).
