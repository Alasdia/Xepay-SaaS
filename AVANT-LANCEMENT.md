# Avant de passer en clés réelles

Constats relevés le 2026-12-24 en lisant le code du retrait, pendant la
refonte de la page d'accueil. **Rien n'a été corrigé.** Xepay n'est pas
lancé : Stripe et Verto sont en clés de test, aucun marchand n'encaisse
d'argent réel, et les textes du site ont été laissés en l'état.

Ce fichier existe pour qu'aucun de ces points ne se découvre après
l'ouverture.

---

## 1. Les contrôles du retrait arrivent après le verrouillage des fonds

`backend/routes/payout.py`

Un clic sur « Retirer des fonds » déclenche deux appels successifs depuis
`frontend/pages/spa/views/solde.js:808-826` :

1. `POST /withdraw` — réussit toujours. Crée un `Withdrawal` en `pending`
   et **verrouille les fonds** : `wallet.available -= montant`,
   `wallet.pending += montant` (lignes 337-338).
2. `POST /withdraw/{id}/process` — c'est seulement là que les conditions
   sont vérifiées.

Les cinq gardes de `process_withdraw` (lignes 400, 407, 410, 415, 424)
lèvent des `HTTPException` **avant** le `try:` de la ligne 427. Le
`except` des lignes 448-452, qui rembourse correctement
(`wallet.pending -= montant`, `wallet.available += montant`, statut
`failed`), ne les attrape donc jamais.

Conséquence : un retrait refusé laisse les fonds en `pending` et le
retrait en `pending`, pas en `failed`.

Le marchand peut les récupérer via `POST /withdrawals/{id}/cancel`
(ligne 837), qui recrédite bien (lignes 856-857) et que la SPA expose.
Mais rien dans le message d'erreur ne le lui indique — ce message est
« Compte bancaire Verto non relié sur le Dashboard Stripe », en partie en
anglais et parlant d'un tableau de bord qui n'est pas le sien.

Pistes : déplacer les gardes **dans** le `try`, ou les exécuter avant la
création du `Withdrawal`.

---

## 2. IBAN ou bénéficiaire Verto manquant : le marchand n'est pas prévenu

`backend/routes/webhook/verto.py:146-148`

```python
if not profile.beneficiary_bank_iban or not profile.verto_beneficiary_id:
    logger.error("Profile %s sans bénéficiaire Verto enregistré - virement impossible", profile.id)
    return {"ok": True}
```

- Seulement un `logger.error`.
- Le retrait **reste bloqué sur `stripe_sent`**, il ne passe pas à `failed`.
- Aucun appel à `send_payout_failed_email`.
- Le webhook répond `{"ok": True}` : Verto considère l'événement traité et
  ne le rejouera pas.

À ce stade, l'argent a **déjà quitté Stripe** — c'est précisément le crédit
du wallet Verto qui déclenche ce code.

Le même trou existe lignes 171-173 : si `create_payment_request` lève
(purposeId absent, API Verto indisponible, bénéficiaire refusé), c'est
encore `logger.exception` puis `return {"ok": True}`, sans changement de
statut ni notification.

À comparer avec la branche `payment.failed` (lignes 201-206), qui fait
tout correctement : statut `failed`, transaction wallet `failed`, et
`send_payout_failed_email`. **Le mécanisme d'alerte existe déjà, il n'est
simplement pas appelé sur ces deux chemins.**

---

## 3. Risque de double envoi si le webhook arrive deux fois

`backend/routes/webhook/verto.py:135-177`

La jambe 1 (`wallet.credit`) cherche le retrait ainsi :

```python
wd = (db.query(Withdrawal)
      .filter(Withdrawal.user_id == profile.user_id, Withdrawal.status == "stripe_sent")
      .order_by(Withdrawal.created_at.desc())
      .first())
```

Trois faiblesses cumulées :

- **Aucun verrou** : pas un seul `with_for_update()` dans tout le fichier.
  Deux livraisons simultanées du même événement trouvent le même
  `Withdrawal` en `stripe_sent` et appellent toutes deux
  `create_payment_request`.
- **Le statut ne passe à `verto_sent` qu'à la fin** (ligne 177), après
  l'appel réseau. La fenêtre de course couvre tout l'appel.
- **`payment_id=str(uuid.uuid4())`** (ligne 169) : un identifiant neuf à
  chaque tentative, donc l'idempotence côté Verto ne peut pas rattraper
  le doublon non plus.

La jambe 2 est protégée (`if not wd or wd.status in ("success", "failed")`,
ligne 186). La jambe 1 ne l'est pas.

Pistes : `with_for_update()` sur la sélection, un `payment_id` déterministe
dérivé de `wd.reference`, et le passage à `verto_sent` avant l'appel.

---

## 4. USD_RATE figé dans le code

`backend/routes/payout.py:411-412`

```python
USD_RATE = 577.325
usd_amount = wd.amount / USD_RATE
```

Taux de change écrit en dur. Aucun appel à une source externe, aucun devis
Verto, aucune date de validité. Il ne bougera qu'au prochain déploiement.

Conséquences à trancher avant l'ouverture :

- Le montant promis au marchand, le montant envoyé à Verto et le montant
  réellement reçu en banque peuvent diverger.
- **Qui absorbe l'écart n'est écrit nulle part.**
- Plus le taux réel s'éloigne de 577,325, plus l'écart grandit — toujours
  au détriment de l'une des deux parties.

À vérifier : Verto expose-t-il un taux ou un devis par API ? Si oui, c'est
lui qui doit faire foi, pas une constante.

Note : la page d'accueil n'annonce **pas** « au taux du jour ». Elle dit
« F CFA, zone UEMOA » et porte la mention « Taux de change du retrait non
inclus ». Rien à corriger côté site tant que le taux reste figé.

---

## 5. Motif de virement Verto choisi au hasard

`backend/routes/webhook/verto.py:160-161`, commentaire déjà présent dans le
code :

```python
# Choix du premier code disponible - NON VÉRIFIÉ qu'il n'y a
# qu'un seul motif pertinent pour un retrait marchand ; si
# plusieurs reviennent, il faudra choisir explicitement lequel
# correspond (ex: "merchant settlement"/"supplier payment").
purpose_id = purposes[0]["id"]
```

Le motif déclaré à Verto est le premier de la liste renvoyée, quel qu'il
soit. Un motif inexact sur un virement transfrontalier est un sujet de
conformité, pas de confort.

---

## 6. Tester le retrait de bout en bout avant les clés réelles

Aucun de ces points ne se voit sans dérouler le parcours complet. À
couvrir en clés de test, avant bascule :

- [ ] Retrait refusé (bénéficiaire Verto absent) : les fonds sont-ils
      rendus, le marchand comprend-il quoi faire ?
- [ ] Retrait abouti : montant reçu en banque **comparé** au montant
      annoncé dans la SPA.
- [ ] Webhook `wallet.credit` rejoué deux fois : un seul virement part-il ?
- [ ] Webhook `payment.failed` : statut `failed` et courriel reçu.
- [ ] Annulation d'un retrait `pending` : fonds recrédités, historique juste.
- [ ] Écart entre `USD_RATE` et le taux réel du jour du test, noté.

Également à faire, hors retrait : les **quatre tests déjà rouges** de
`backend/tests/test_webhook_checkout_session_race.py`. Ils échouaient
avant les modifications du 2026-12-24 et échouent toujours.

---

## 7. Brancher le vrai taux, puis confirmer la couverture contractuelle

Deux chantiers distincts, dans cet ordre.

**Le taux.** Côté site, le taux de change vit à un seul endroit :
`TAUX_XOF` dans `frontend/pages/marketing/tarifs.js`, marqué
`exemple: true`. Le libellé affiché ("1 USD = 577,325 F CFA, taux
d'exemple") est écrit **depuis cette constante**, pas recopié : il ne peut
pas diverger du calcul. Quand l'API Verto fournira un taux ou un devis,
c'est cette constante qu'il faut remplacer, et elle seule côté site.

Côté backend, `USD_RATE` dans `backend/routes/payout.py:411` reste à
aligner séparément (voir section 4). Les deux valeurs sont aujourd'hui
identiques mais **indépendantes** : rien ne les lie, rien ne signalerait
qu'elles se séparent.

**La couverture contractuelle.** Avant d'annoncer quoi que ce soit en
production, confirmer avec Verto que notre contrat couvre bien les trois
services présentés sur la page d'accueil :

- [ ] le **compte en dollars** (détention de solde USD pour le marchand) ;
- [ ] le **change USD vers XOF** (qui exécute, à quel taux, avec quelle
      marge, et qui la perçoit) ;
- [ ] le **virement XOF** vers une banque de la zone UEMOA.

Tant que ces trois points ne sont pas confirmés par écrit, la section
"Vos dollars, vos francs CFA" décrit une intention, pas un service rendu.
Elle porte la mention "Données d'exemple", ce qui ne suffira plus une fois
le produit ouvert.

Les deux cards **Mobile money** et **Cartes Xepay** sont déjà écrites dans
le balisage mais `hidden` : même exigence avant de les montrer.

## 8. Libellé "Crédité" absent du tableau de bord

Le texte marketing du bloc "Solde et retraits" (page /fonctionnalite)
montre un retrait passer par "En attente" puis "Crédité". Ce second mot
n'existe nulle part dans le produit réel : le cycle d'un retrait
(`backend/routes/payout.py`, `backend/routes/webhook/verto.py`) est
`pending` → `processing` → (mot de statut brut du Payout Stripe) →
`verto_sent` → `success`/`failed`/`canceled`, et le seul texte affiché au
marchand entre ces étapes est `"Retrait en attente"`, `"Retrait annulé"`
ou `"Retrait échoué"` (`frontend/pages/spa/views/solde.js`, via
`tx.description`). **Aucun libellé "Crédité" n'existe pour un retrait
réussi** - juste le statut interne `success`, jamais traduit en français
ni affiché distinctement du reste de l'historique.

À faire avant que la page marketing et le produit se contredisent : poser
ce libellé quelque part (`tx.description = "Retrait crédité"` au moment où
`verto.py` passe `wd.status = "success"`, ou un mapping équivalent côté
frontend) - décision produit, pas codée ici à la demande explicite du
2026-12-26.

## 9. Lien Stripe Express → wallet Verto, cassé depuis le passage à dashboard="none"

Repéré en vérifiant la documentation marketing (`documentation.js`,
"Retirer vers une banque locale UEMOA") : la liaison entre le wallet USD
généré par Verto et le compte Stripe connecté repose sur
`backend/routes/webhook/stripe.py:641`, qui ne fait que **détecter** un
rapprochement (comparaison des 4 derniers chiffres du compte bancaire)
sur les `external_accounts` du compte Stripe. Le commentaire du code le
dit explicitement : *"Détecte que le marchand a ajouté lui-même le
compte bancaire Verto sur son Dashboard Express (option A) - Xepay n'a
pas le droit de le créer à sa place."*

Or la configuration SaaS stricte actuelle (`stripe_service.
create_merchant_account`, confirmé en direct sur un compte réel ce
même jour : `account.controller.stripe_dashboard.type == "none"`) ne
donne **plus aucun accès à un Dashboard Express** à qui que ce soit créé
depuis cette bascule. Aucune "option B" (ajout de l'external_account par
API, depuis Xepay) n'a été trouvée dans le code.

**Conséquence possible, à vérifier avant tout retrait réel** : pour un
compte créé après le passage à `dashboard="none"`,
`profile.stripe_external_account_id` pourrait ne jamais se renseigner,
et le retrait vers la banque locale UEMOA ne jamais aboutir côté Stripe -
indépendamment de tout ce qui a été vérifié ailleurs sur Verto. À tester
de bout en bout sur un compte créé APRÈS la bascule, pas seulement sur
un compte antérieur, avant d'annoncer que les retraits fonctionnent.

## 10. Capabilities Bancontact, iDEAL et EPS à vérifier en mode live

La page `/fonctionnalite` annonce Bancontact, iDEAL | Wero et EPS parmi
les moyens de paiement proposés aux clients du marchand. La
documentation Stripe confirme que ces trois moyens sont **ouverts à une
entreprise domiciliée aux États-Unis** - les trois pages listent bien
`US` dans « Business location » (`AMER: CA, MX, US`), ce qui couvre le
cas d'Alasdia Technologies LLC et des comptes connectés créés depuis les
États-Unis :

- `https://docs.stripe.com/payments/bancontact` → `Business location: AT, AU, BE, ..., MX, NL, ..., US`
- `https://docs.stripe.com/payments/ideal` → même liste, `US` inclus
- `https://docs.stripe.com/payments/eps` → même liste, `US` inclus

Mais être *éligible* ne veut pas dire être *activé*. Les trois pages
précisent que le compte « might be reviewed after activation to confirm
eligibility », et la capability peut rester `inactive` ou `pending` sans
que rien ne le signale côté Xepay.

**À faire avant le lancement** : sur un compte marchand connecté réel,
en **mode live** (pas en test), vérifier que les trois capabilities
valent bien `active` :

```
stripe.Account.retrieve("acct_...")["capabilities"]
# attendu : bancontact_payments = "active"
#           ideal_payments      = "active"
#           eps_payments        = "active"
```

Si l'une des trois n'est pas `active`, le moyen de paiement
correspondant ne s'affichera pas au checkout alors que la page
marketing le promet : il faut soit demander l'activation à Stripe, soit
retirer la ligne de `fonctionnalite.js` (bloc `#mode-de-paiement`) et du
bloc « Payé dans la devise du client » de la maquette.

Pour mémoire, BLIK a été retiré de `/fonctionnalite` le 2026-12-25 pour
cette raison même : il n'accepte que le PLN et exige un client en
Pologne, donc il n'aurait jamais pu servir à encaisser en EUR ou en USD.
Il reste cité dans `marketing/views/tarif.js:213` (« BLIK — Pologne »),
non modifié à ce stade.

## 11. Remplacer `USD_RATE = 577.325` par un vrai devis Verto

`backend/routes/payout.py:411-412` convertit le retrait avec une constante.
La §4 dit pourquoi c'est intenable. Voici le plan de remplacement.

### 11.1 Ce que dit la documentation Verto

Vérifié le 2026-12-25 sur `docs.verto.co/docs/fx-quote-length` :

- `POST {VERTO_EXCHANGE_BASE_URL}/fx/quote` renvoie un `vfxToken` qui
  **verrouille le taux**. La fonction existe déjà, non testée :
  `services/verto_service.py:556 get_fx_quote()`.
- **La validité par défaut est de 30 secondes**, pour tous les flux FX
  standards (Instant FX, Fund Later, Inline FX).
- Jeton périmé → `{"code": 400, "message": "VFX token has expired"}`.
- La doc est explicite : *« Do not cache vfxToken values — each token is
  single-use and time-limited »* et *« Request the rate as close to
  execution as possible »*.
- Des **fenêtres étendues** existent, mais uniquement par accord
  commercial préalable, configuré sur le compte, avec une prime de risque
  sur le taux. À négocier via `enterpriseapi.support@vertofx.com`.
- Le jeton se consomme ensuite dans `create_fx_trade_payout()`
  (`verto_service.py:581`, `paymentType=convertWalletPayout`), lui aussi
  non testé.

**Conséquence de conception.** 30 secondes ne suffisent pas à un écran de
confirmation humain. On ne peut donc PAS afficher un taux ferme, attendre
que le marchand lise, puis exécuter. Il faut deux temps.

### 11.2 Parcours en deux temps

1. **Écran de saisie — taux indicatif.** Le marchand saisit son montant.
   On affiche un taux *indicatif*, repris de la même source que le site
   public (route `/api/public/taux/usd-xof`, § marketing), plus les frais
   connus et une estimation du montant reçu. Libellé : « Taux indicatif,
   le taux ferme sera affiché à la confirmation. » Jamais « taux garanti ».
2. **Écran de confirmation — taux ferme, 30 s.** Au clic sur
   « Continuer », appel immédiat de `get_fx_quote()`. On affiche le taux
   ferme, les frais, **le montant exact en F CFA** et un compte à rebours
   visible. Le marchand a un seul clic dans la fenêtre.
3. **Expiration.** Si le jeton expire avant le clic, ou si Verto répond
   `VFX token has expired`, on redemande un devis, on affiche le nouveau
   taux et le nouveau montant, et **on redemande la confirmation**. Jamais
   d'exécution silencieuse sur un taux que le marchand n'a pas vu.

À arbitrer : si ce double écran est jugé trop lourd, négocier une fenêtre
étendue avec Verto. C'est un sujet commercial, pas technique.

### 11.3 Ce qu'on enregistre

Le `Withdrawal` doit porter le devis accepté, pas le déduire après coup :

- `fx_rate` — `Numeric(18, 8)`, le taux ferme retenu ;
- `fx_quote_token` — le `vfxToken` consommé ;
- `fx_quoted_at` / `fx_expires_at` — horodatages du devis ;
- `amount_xof_quoted` — le montant exact promis au marchand ;
- `fx_source` — `"verto"`, pour distinguer des retraits historiques
  convertis à 577,325.

Sans ces colonnes, on ne peut pas répondre à un marchand qui conteste le
montant reçu.

### 11.4 Règles dures

- **Aucun taux de secours pour un vrai retrait.** Si Verto ne rend pas de
  devis, le retrait est **refusé avant toute écriture sur le solde** :
  pas de verrouillage de fonds, pas de ligne `Withdrawal` en `pending`,
  un message clair au marchand. Le taux de repli du site public est
  *indicatif* et ne doit jamais servir à exécuter.
- **Tous les montants en `Decimal`, jamais en `float`.** Aujourd'hui
  `payout.py` fait `wd.amount / USD_RATE` puis `int(usd_amount * 100)` en
  virgule flottante. À reprendre entièrement en `Decimal` avec un
  arrondi explicite (`ROUND_HALF_UP`) et la conversion en centimes faite
  en dernier. Même règle pour l'affichage.
- Le devis se demande **après** les contrôles d'éligibilité et de solde,
  et **avant** le verrouillage des fonds — sinon on brûle des jetons de
  30 secondes sur des retraits qui vont échouer (voir §1, qui dit déjà
  que les contrôles arrivent trop tard).

### 11.5 À vérifier en sandbox avant de coder

1. `get_fx_quote()` répond-elle réellement sur le sandbox, et avec quels
   noms de champs exacts (`vfxToken`, `rate`, `expiry`) ?
2. `create_payment_request()` fait-elle déjà la conversion USD→XOF toute
   seule ? Le commentaire de `get_fx_quote` dit que ce n'est **pas
   confirmé**. Si oui, tout le flux `fx/quote` + `fx/payments` est inutile
   et il faut plutôt lire le taux appliqué sur la réponse du paiement.
3. `VERTO_XOF_CURRENCY_ID` vaut `0` par défaut et le code dit lui-même
   « NON VÉRIFIÉ » (`verto_service.py:184-188`). À résoudre avant tout test.
4. Existe-t-il un endpoint de taux **non engageant** (« Get bulk FX
   rates », vu dans la navigation de la doc) ? Il serait préférable au
   taux BCE pour l'étape 1, puisqu'il viendrait du même teneur de marché
   que le devis ferme.

### 11.6 Divergence à corriger en même temps

Deux taux cohabitent aujourd'hui dans le code, et ce n'est écrit nulle part :

- le **crédit** du solde lit la table `exchange_rates` (USD→XOF), avec un
  **repli codé à 600** — `routes/webhook/paiement.py:466-472` ;
- le **retrait** utilise `577.325` en dur — `routes/payout.py:411`.

Le solde est donc crédité à un taux et débité à un autre. Pour mémoire,
le taux BCE du 2026-12-24 donnait **613,331** (655,957 ÷ 1,0695) : les
trois valeurs diffèrent de plusieurs pour cent. À traiter avec §4.

**Un quatrième taux existe désormais, et il ne doit jamais servir à
exécuter.** Le site public affiche un taux issu de
`backend/services/taux_marketing.py` : référence BCE moins
`MARGE_CHANGE` (2 % par défaut, `MARGE_CHANGE_XOF` en variable
d'environnement). Il est **indicatif**, destiné à l'affichage seul, et
sert `/api/public/taux/usd-xof`. Le retrait réel doit passer par un
devis Verto (§11.1 à §11.4), jamais par ce taux ni par son repli. La
table qui le stocke, `marketing_fx_rates`, est volontairement distincte
d'`exchange_rates` pour qu'aucun chemin d'argent ne puisse le lire.
