# Steam, web public et rémunération

> **Avertissement.** Ce document est un aide-mémoire technique et produit, pas
> un conseil juridique ou fiscal. Avant de vendre le jeu, fais valider les
> contrats, la fiscalité et la protection des données par un professionnel
> (avocat, expert-comptable) dans ton pays.

## 1. Peut-on être rémunéré ?

Oui. Un jeu peut être vendu sur Steam, monétisé sur le web, ou les deux. Les
modèles réalistes pour Life Arena :

| Modèle | Avantages | Inconvénients |
|---|---|---|
| Premium Steam + démo web gratuite | revenu direct, page Steam, wishlists | la démo web doit donner envie sans remplacer le jeu |
| Free-to-play partout + cosmétiques | grande audience, pas de barrière | dépend d'un volume élevé, serveurs coûteux |
| Supporter pack / battle pass cosmétique | revenu récurrent, respecte l'équilibre | demande du contenu et une communauté |
| Publicité web | facile à brancher | revenus faibles, consentement, nuit à l'expérience |
| Dons / financement participatif | simple au début | imprévisible, ne finance pas les serveurs |

**Recommandation :** commencer par une **démo web gratuite** (Arcade, une
arène, quelques constructions) et un **jeu complet premium sur Steam** avec
cosmétiques inclus, achievements et cloud saves. Si les serveurs coûtent trop
cher, passer plus tard à un modèle free-to-play avec cosmétiques, mais
**jamais de pay-to-win** : le gameplay reste identique pour tous.

### Ordre de grandeur des revenus

Exemple purement illustratif : jeu à 10 €, 1 000 ventes.

| Poste | Montant |
|---|---|
| Brut | 10 000 € |
| Part Steam (~30 %) | −3 000 € |
| TVA / taxes locales | selon ton pays et ton statut |
| Remboursements / frais de paiement | quelques % |
| Hébergement serveur | 20–200 €/mois selon l'audience |
| Net avant impôt | à calculer avec ton comptable |

Steam prélève sa part et gère la TVA sur les ventes Steam. Pour le web, il faut
un **merchant of record** (Paddle, Stripe Tax, etc.) ou gérer la TVA soi-même :
ce n'est pas un détail. Un jeu à 10 € ne rapporte pas 10 €.

## 1 bis. Combien coûte réellement une sortie Steam ?

### Coûts directs

| Poste | Minimum (tout seul) | Réaliste (sortie propre) |
|---|---|---|
| Steam Direct | ~100 $ (frais par app, à vérifier) | ~100 $ |
| Société / comptable | 0 € (micro-entreprise, DIY) | 500–1 500 €/an |
| Juridique (EULA, CGV, confidentialité) | 0 € (modèles à adapter) | 500–2 000 € |
| Recherche de marque | 0 € (recherche web) | 250–1 000 € |
| Art / audio / musique | 0 € (solo, CC0) | 500–3 000 € |
| Hébergement serveur | 0–10 €/mois (petit VPS) | 20–100 €/mois |
| Nom de domaine | 10–20 €/an | 10–20 €/an |
| Marketing | 0 € | 500–5 000 € |
| **Total initial** | **~150–300 €** | **1 000–5 000 €+** |

Le **temps** est le vrai coût : une démo solo peut prendre 2–3 mois à temps
partiel ; le multi, le web et le polish ajoutent plusieurs mois. À 10 €, Steam
laisse environ 7 € par vente ; il faut ~15 ventes pour rembourser les 100 $ de
Steam Direct, et ~150 ventes pour ~1 000 € avant impôt.

### Coûts récurrents

- Serveur web : 10–100 €/mois au début, davantage si la démo gratuite attire.
- Support, mises à jour, modération, comptabilité.
- Un serveur de démo gratuit peut coûter plus cher que Steam : prévoir un
  plafond mensuel, une file d'attente ou une limite de salles.

### Verdict

- **Steam seul n'est pas cher** : ~100 $ + ~0–300 € si tu fais tout toi-même.
- Une sortie « propre » (art, juridique, marketing) coûte plutôt
  **1 000–3 000 €** hors temps.
- Si ton budget est très serré, ne paie pas Steam tout de suite : publie une
  **démo web / itch.io gratuite**, construis une communauté et des wishlists,
  et garde les 100 $ pour quand le jeu est prêt.
- Ne dépense pas en trailer/art avant d'avoir validé que le Purist et l'Arcade
  sont amusants.

## 2. Spécifique à Steam

- **Steamworks** : compte partenaire, contrat, informations fiscales et
  bancaires, frais d'application (Steam Direct, généralement 100 $ par app,
  à vérifier au moment du dépôt).
- **Page magasin** : captures, trailer, description, tags, configuration
  système, questionnaire de contenu (IARC) pour la classification d'âge.
- **Build** : version Windows (et Linux/Steam Deck si tu veux), testée sur une
  machine propre, sans dépendance à un runtime installé par l'utilisateur.
- **Steam Deck** : support manette, texte lisible, Proton. Le jeu est jouable
  à la souris/clavier, mais une manette et un mode plein écran aident.
- **Achievements / Cloud / Rich Presence** : optionnels au lancement, mais
  attendus par une partie des joueurs. Ils nécessitent le SDK Steamworks.
- **Microtransactions** : si tu vends des cosmétiques dans le jeu Steam,
  utiliser le portefeuille Steam et les règles Steamworks ; ne pas contourner
  la plateforme.
- **Clés Steam** : tu peux en générer, mais les vendre moins cher ailleurs ou
  les utiliser pour contourner la commission peut être mal vu. Les clés sont
  prévues pour la distribution, pas pour casser le prix Steam.
- **Remboursements** : politique Steam (environ 2 h de jeu / 14 jours). Prévoir
  un jeu qui donne une bonne première heure.
- **Prix régionaux** : Steam les gère ; ne pas promettre un prix unique mondial.
- **Cross-play** : si le web et Steam partagent les serveurs, prévoir un compte
  ou un identifiant commun (Steam OpenID / compte maison).

## 3. Spécifique au web public

- **Hébergement** : chaque salle de 10 joueurs coûte du CPU et de la bande
  passante. Une démo gratuite peut être limitée (une salle par région, file
  d'attente, durée de session). Prévoir un plafond de coût mensuel.
- **WebSocket + TLS** : reverse proxy, `wss://`, protection DDoS (Cloudflare ou
  équivalent), limites de connexion par IP.
- **Comptes** : au minimum un pseudo invité ; pour les cosmétiques et le
  cross-progression, un compte (OAuth Discord/Steam/Google) et une base de
  données.
- **RGPD / ePrivacy** : politique de confidentialité, consentement aux cookies
  et à la mesure d'audience, durée de conservation, droit à l'effacement,
  sous-traitants (hébergeur, paiement, analytics). Si le jeu est accessible
  dans l'UE, c'est obligatoire dès qu'il y a des données personnelles.
- **Modération** : pseudos, chat, signalements, blocage. Le chat en jeu est du
  contenu utilisateur : prévoir des règles et un moyen de retirer un message.
  Le **DSA** européen peut s'appliquer si tu héberges du contenu utilisateur.
- **Mineurs** : un jeu en ligne avec chat peut attirer des enfants. Prévoir une
  règle d'âge, un contrôle parental, et éviter la collecte de données inutile.
  **COPPA** (États-Unis) et **RGPD** (UE) imposent des précautions.
- **Paiements** : Stripe/Paddle pour les cosmétiques, avec un merchant of
  record qui gère la TVA. Ne jamais stocker de numéro de carte. Prévoir les
  remboursements et la fraude.
- **Publicité** : possible, mais elle exige un consentement, dégrade le jeu et
  rapporte peu à petite échelle. À éviter au lancement.
- **Compatibilité** : Chrome/Edge/Firefox/Safari récents, mobile paysage,
  manette Bluetooth, audio après interaction utilisateur.
- **Anti-triche** : le client web est modifiable ; le serveur doit rester
  autoritaire (c'est déjà l'architecture).

## 4. Juridique et administratif

### Statut et fiscalité

- Créer une structure (micro-entreprise, SASU, etc.) avant d'encaisser des
  revenus réguliers ; les plateformes demandent des informations fiscales.
- Déclarer les ventes Steam et web ; la TVA dépend du pays de consommation.
- Tenir une comptabilité des revenus, des frais (Steam, serveurs, assets) et
  des taxes.

### Contrats et documents

- **EULA** (contrat utilisateur) et **CGV** pour le web.
- **Politique de confidentialité** et **politique de cookies**.
- **Politique de remboursement** (cohérente avec Steam et la loi locale).
- **Mentions légales** (éditeur, hébergeur, contact).
- **Conditions de modération** et de signalement.

### Propriété intellectuelle

- Le **Jeu de la Vie de Conway** est un concept mathématique : les règles ne
  sont pas protégeables. En revanche, le nom, le logo, les visuels, la musique
  et le code le sont.
- **Cherche une marque** avant de figer « Life Arena » (INPI, EUIPO, USPTO,
  recherche web). « Game of Life » est utilisé par plusieurs projets ; évite
  un nom trop proche d'un jeu existant.
- **Assets** : utilise des ressources CC0 ou achetées avec licence commerciale ;
  conserve les preuves de licence. Ne copie pas de sprites, sons ou musiques.
- **Attribution Conway** : mentionner « inspiré du Jeu de la Vie de John
  Horton Conway » est une bonne pratique, sans revendiquer sa marque.
- **Licence MIT du moteur** : MIT autorise l'usage commercial et les dérivés
  propriétaires, à condition de conserver la notice de copyright et la
  licence. Tu peux vendre le jeu, mais d'autres peuvent réutiliser le code du
  moteur.
- **Licence du jeu** : si le code du jeu est aussi MIT, n'importe qui peut le
  réutiliser. Si tu veux garder le jeu propriétaire, garde le moteur MIT et
  place le code du jeu sous une licence propriétaire/EULA. Décide-le **avant**
  d'accepter des contributions externes.
- **Contributions** : si des personnes contribuent, utilise un CLA ou un DCO
  pour pouvoir relicencier/commercialiser sans blocage.

### Jeu et plateformes

- **Loot boxes / récompenses aléatoires payantes** : éviter. Si tu en as, les
  taux doivent être divulgués et la classification d'âge peut changer.
- **Publicité mensongère** : les captures et le trailer doivent montrer le jeu
  réel.
- **Accessibilité** : contraste, taille de texte, remapping, réduction du
  screen shake. De plus en plus attendu, et parfois encadré (European
  Accessibility Act).
- **Sécurité** : mots de passe hachés, secrets hors du dépôt, sauvegardes,
  plan de réponse aux incidents.

## 5. Plan de lancement recommandé

1. **Démo web gratuite** : mode Arcade, une arène, 2–4 joueurs/bots, lien
   partageable. Objectif : wishlists et retours.
2. **Page Steam** dès que la démo est stable : trailer, captures, description,
   questionnaire d'âge. Objectif : wishlists avant la sortie.
3. **Version Steam premium** (8–12 €) : contenu complet, achievements, cloud,
   mode Purist, éditeur de motifs, cosmétiques inclus.
4. **Après le lancement** : mesurer le coût serveur par joueur. Si la démo web
   coûte plus qu'elle ne rapporte, ajouter un supporter pack ou passer à un
   modèle free-to-play cosmétique — en le communiquant clairement.

### Budget initial réaliste

| Poste | Ordre de grandeur |
|---|---|
| Steam Direct | ~100 $ (à vérifier) |
| Serveur de démo | 10–100 €/mois |
| Nom de domaine / TLS | 10–30 €/an |
| Assets (si tu n'es pas artiste) | 0–2 000 € |
| Juridique/comptabilité | variable, souvent le vrai coût |
| Marketing | 0–plusieurs milliers d'€ |

## 6. Checklist avant publication

- [ ] Recherche de marque et nom définitif.
- [ ] EULA, CGV, confidentialité, cookies, remboursement.
- [ ] Classification d'âge (IARC pour Steam, équivalent web).
- [ ] Notices MIT du moteur dans le jeu et les crédits.
- [ ] Licences des assets et de la musique archivées.
- [ ] Comptes : suppression, export, conservation limitée.
- [ ] Modération du chat et des pseudos, signalements.
- [ ] Rate limits, anti-DDoS, sauvegardes.
- [ ] Paiement et fiscalité validés (si monétisation).
- [ ] Politique « pas de pay-to-win ».
- [ ] Page Steam, trailer, captures, build de test.
- [ ] Plafond de coût serveur et file d'attente.
- [ ] Analytics avec consentement (si utilisées).

## 7. Implications pour l'architecture

- Prévoir **Steam OpenID** et un **compte maison** pour le cross-play.
- Séparer **contenu payant** (cosmétiques) et **état de jeu** ; le serveur ne
  doit jamais accorder un avantage de puissance à un achat.
- Prévoir un **mode hors ligne** pour la version Steam (le mode solo ne doit
  pas dépendre d'un serveur).
- Prévoir un **drapeau de build** (`web_demo`, `steam_full`) pour limiter les
  modes/arènes de la démo.
- Prévoir une **télémétrie consentie** et un tableau de bord des coûts serveur.
- Les sauvegardes cloud et les cosmétiques doivent être liés à un compte, pas
  au client.
