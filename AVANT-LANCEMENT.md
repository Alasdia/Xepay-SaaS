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
