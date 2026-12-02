const cursor=document.getElementById('cursor'),ring=document.getElementById('cursor-ring');
let mx=0,my=0,rx=0,ry=0;
document.addEventListener('mousemove',e=>{mx=e.clientX;my=e.clientY});
(function anim(){cursor.style.left=mx+'px';cursor.style.top=my+'px';rx+=(mx-rx)*.14;ry+=(my-ry)*.14;ring.style.left=rx+'px';ring.style.top=ry+'px';requestAnimationFrame(anim)})();
document.querySelectorAll('a,button,input,.terms-row,.custom-check,.pw-eye').forEach(el=>{
  el.addEventListener('mouseenter',()=>{cursor.style.width='18px';cursor.style.height='18px';ring.style.width='48px';ring.style.height='48px'});
  el.addEventListener('mouseleave',()=>{cursor.style.width='9px';cursor.style.height='9px';ring.style.width='32px';ring.style.height='32px'});
});
const cv=document.getElementById('bg-canvas'),ctx=cv.getContext('2d');
function resize(){cv.width=window.innerWidth;cv.height=window.innerHeight}
resize();window.addEventListener('resize',resize);
const pts=Array.from({length:55},()=>({x:Math.random()*cv.width,y:Math.random()*cv.height,vx:(Math.random()-.5)*.3,vy:(Math.random()-.5)*.3,r:Math.random()*1.3+.35,o:Math.random()*.26+.07}));
const GC=22,GR=13;let gf=Array.from({length:GC*GR},()=>0);
(function tf(){gf[Math.floor(Math.random()*gf.length)]=1;setTimeout(tf,Math.random()*700+150)})();
// Couleur des particules du canvas de fond - suit le mode actif (cyan en
// login, violet en signup), mise à jour par switchMode() plus bas.
let particleRGB = currentMode() === 'signup' ? '168,85,247' : '0,229,255';
(function draw(){
  ctx.clearRect(0,0,cv.width,cv.height);
  const cw=cv.width/GC,ch=cv.height/GR;
  ctx.strokeStyle='rgba(255,255,255,.016)';ctx.lineWidth=.5;
  for(let c=0;c<=GC;c++){ctx.beginPath();ctx.moveTo(c*cw,0);ctx.lineTo(c*cw,cv.height);ctx.stroke()}
  for(let r=0;r<=GR;r++){ctx.beginPath();ctx.moveTo(0,r*ch);ctx.lineTo(cv.width,r*ch);ctx.stroke()}
  for(let i=0;i<gf.length;i++){gf[i]=Math.max(0,gf[i]-.016);if(gf[i]>0){ctx.fillStyle=`rgba(${particleRGB},${gf[i]*.028})`;ctx.fillRect((i%GC)*cw,Math.floor(i/GC)*ch,cw,ch)}}
  pts.forEach(p=>{
    p.x+=p.vx;p.y+=p.vy;
    if(p.x<0)p.x=cv.width;if(p.x>cv.width)p.x=0;
    if(p.y<0)p.y=cv.height;if(p.y>cv.height)p.y=0;
    ctx.beginPath();ctx.arc(p.x,p.y,p.r,0,Math.PI*2);ctx.fillStyle=`rgba(${particleRGB},${p.o})`;ctx.fill();
  });
  for(let i=0;i<pts.length;i++)for(let j=i+1;j<pts.length;j++){
    const dx=pts[i].x-pts[j].x,dy=pts[i].y-pts[j].y,d=Math.sqrt(dx*dx+dy*dy);
    if(d<100){ctx.beginPath();ctx.moveTo(pts[i].x,pts[i].y);ctx.lineTo(pts[j].x,pts[j].y);ctx.strokeStyle=`rgba(${particleRGB},${(1-d/100)*.075})`;ctx.lineWidth=.4;ctx.stroke()}
  }
  requestAnimationFrame(draw);
})();
const ICONS = {
  success: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="var(--green)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  error:   `<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="var(--red)" stroke-width="1.6"/><path d="M12 8v4M12 16h.01" stroke="var(--red)" stroke-width="1.8" stroke-linecap="round"/></svg>`,
  warning: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" stroke="var(--gold)" stroke-width="1.6"/><path d="M12 9v4M12 17h.01" stroke="var(--gold)" stroke-width="1.8" stroke-linecap="round"/></svg>`,
  info:    `<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="var(--mode-accent)" stroke-width="1.6"/><path d="M12 16v-4M12 8h.01" stroke="var(--mode-accent)" stroke-width="1.8" stroke-linecap="round"/></svg>`,
};
const COLORS = { success:'var(--green)', error:'var(--red)', warning:'var(--gold)', info:'var(--mode-accent)' };
function showToast(type='info', title='', message='', duration=4000) {
  const container = document.getElementById('toast-container');
  const t = document.createElement('div');
  t.className = 'toast';
  t.style.setProperty('--toast-color', COLORS[type]);
  t.innerHTML = `
    <div class="toast-icon-wrap">${ICONS[type]}</div>
    <div class="toast-body">
      <div class="toast-title">${title}</div>
      <div class="toast-msg">${message}</div>
    </div>
    <div class="toast-close" onclick="closeToast(this.closest('.toast'))">
      <svg width="10" height="10" viewBox="0 0 12 12" fill="none"><path d="M1 1l10 10M11 1L1 11" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
    </div>
    <div class="toast-progress" style="width:100%"></div>
  `;
  container.appendChild(t);
  const bar = t.querySelector('.toast-progress');
  requestAnimationFrame(() => {
    bar.style.transition = `width ${duration}ms linear`;
    bar.style.width = '0%';
  });
  const timer = setTimeout(() => closeToast(t), duration);
  t._timer = timer;
  return t;
}
function closeToast(t) {
  if (!t || !t.parentNode) return;
  clearTimeout(t._timer);
  t.classList.add('hide');
  setTimeout(() => t.remove(), 380);
}
function togglePw() {
  const inp = document.getElementById('password');
  const open = document.getElementById('eyeOpen');
  const closed = document.getElementById('eyeClosed');
  if (inp.type === 'password') {
    inp.type = 'text';
    open.style.display = 'none';
    closed.style.display = 'block';
  } else {
    inp.type = 'password';
    open.style.display = 'block';
    closed.style.display = 'none';
  }
}
function checkStrength(val) {
  const el = document.getElementById('pwStrength');
  if (currentMode() !== 'signup') return;
  const label = document.getElementById('strengthLabel');
  const bars = [document.getElementById('sb1'), document.getElementById('sb2'), document.getElementById('sb3'), document.getElementById('sb4')];
  if (!val) { el.classList.remove('visible'); return }
  el.classList.add('visible');
  let score = 0;
  if (val.length >= 8) score++;
  if (/[A-Z]/.test(val)) score++;
  if (/[0-9]/.test(val)) score++;
  if (/[^A-Za-z0-9]/.test(val)) score++;
  const configs = [
    { cls: 's1', label: 'FAIBLE', color: 'var(--red)' },
    { cls: 's2', label: 'MOYEN', color: 'var(--gold)' },
    { cls: 's3', label: 'BON', color: 'var(--cyan)' },
    { cls: 's4', label: 'FORT', color: 'var(--green)' },
  ];
  bars.forEach((b, i) => {
    b.className = 'sbar';
    if (i < score) b.classList.add(configs[score - 1].cls);
  });
  if (score > 0) {
    label.textContent = configs[score - 1].label;
    label.style.color = configs[score - 1].color;
  } else {
    label.textContent = '';
  }
}
let termsAccepted = false;
function toggleTerms() {
  termsAccepted = !termsAccepted;
  const check = document.getElementById('termsCheck');
  if (termsAccepted) check.classList.add('checked');
  else check.classList.remove('checked');
}

// ─── Bascule login/signup sans rechargement ────────────────────────────
// Mode initial déjà posé sur <html> par le script inline de login.html
// (avant tout rendu, pour ne jamais laisser voir les deux blocs à la
// fois) - currentMode() le relit simplement, switchMode() le change à la
// volée (clic sur le lien de pied de carte) en gardant l'historique du
// navigateur cohérent (pushState, pas de rechargement).
function currentMode() {
  return document.documentElement.dataset.mode === 'signup' ? 'signup' : 'login';
}
function applyModeChrome(mode) {
  const btn = document.getElementById('authSubmitBtn');
  const pwd = document.getElementById('password');
  if (mode === 'signup') {
    btn.innerHTML = 'Créer mon compte →';
    pwd.placeholder = 'Min. 8 caractères';
    pwd.autocomplete = 'new-password';
    particleRGB = '168,85,247';
  } else {
    btn.innerHTML = 'Se connecter →';
    pwd.placeholder = '••••••••••';
    pwd.autocomplete = 'current-password';
    particleRGB = '0,229,255';
  }
}
function switchMode(e, mode) {
  if (e) e.preventDefault();
  if (mode === currentMode()) return;
  document.documentElement.dataset.mode = mode;
  // Email conservé (l'utilisateur vient de le taper, pas de raison de le
  // perdre) ; mot de passe et sous-états (2FA, mot de passe oublié,
  // CGU) réinitialisés - ils n'ont plus de sens une fois le mode changé.
  document.getElementById('password').value = '';
  document.getElementById('twofa-field').style.display = 'none';
  document.getElementById('forgot-fields').style.display = 'none';
  document.getElementById('email').disabled = false;
  document.getElementById('password').disabled = false;
  document.querySelector('.btn-google').style.display = '';
  resetGoogleBtn();
  awaitingTwoFa = false;
  termsAccepted = false;
  document.getElementById('termsCheck').classList.remove('checked');
  document.getElementById('pwStrength').classList.remove('visible');
  const btn = document.getElementById('authSubmitBtn');
  btn.disabled = false;
  btn.classList.remove('success');
  applyModeChrome(mode);
  history.pushState({}, '', mode === 'signup' ? '/signup' : '/login');
}
window.addEventListener('popstate', () => {
  const path = window.location.pathname;
  const mode = path.indexOf('signup') !== -1 ? 'signup' : 'login';
  document.documentElement.dataset.mode = mode;
  applyModeChrome(mode);
});

let awaitingTwoFa = false;
let twoFaEmail = '';
let twoFaWorkspaceId = '';
let twoFaPreAuthToken = '';

function handleSubmit() {
  if (currentMode() === 'signup') { signup(); return; }
  const forgotOpen = document.getElementById('forgot-fields').style.display !== 'none';
  if (awaitingTwoFa) {
    verifyTwoFaCode();
  } else if (forgotOpen) {
    submitForgotPassword();
  } else {
    login();
  }
}
function toggleForgotPassword(e) {
  e.preventDefault();
  const fields = document.getElementById('forgot-fields');
  fields.style.display = fields.style.display === 'none' ? 'block' : 'none';
}
async function submitForgotPassword() {
  const email = document.getElementById('email').value.trim();
  const code = document.getElementById('forgot-code').value.trim();
  const new_password = document.getElementById('forgot-new-pwd').value;
  const confirm_password = document.getElementById('forgot-confirm-pwd').value;

  if (!email || !code || !new_password || !confirm_password) {
    showToast('warning', 'CHAMPS MANQUANTS', 'Veuillez remplir tous les champs.');
    return;
  }
  if (code.length !== 6) {
    showToast('warning', 'CODE INVALIDE', 'Le code Authenticator doit faire 6 chiffres.');
    return;
  }
  if (new_password !== confirm_password) {
    showToast('error', 'ERREUR', 'Les mots de passe ne correspondent pas.');
    return;
  }
  const btn = document.getElementById('btnResetPwd');
  btn.innerHTML = '<span class="spin"></span>Réinitialisation...';
  btn.disabled = true;
  try {
    const res = await fetch('https://api.xepay.finance/reset-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: email,
        code: code,
        new_password: new_password,
        confirm_password: confirm_password
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Erreur lors de la réinitialisation');
    showToast('success', 'SUCCÈS', 'Mot de passe mis à jour avec succès.');
    document.getElementById('forgot-fields').style.display = 'none';
  } catch (err) {
    showToast('error', 'ERREUR', err.message);
  } finally {
    btn.innerHTML = 'Réinitialiser le mot de passe →';
    btn.disabled = false;
  }
}
async function login() {
  const btn = document.getElementById('authSubmitBtn');
  const email = document.getElementById('email').value.trim();
  const password = document.getElementById('password').value;

  if (!email || !password) {
    showToast('warning', 'CHAMPS MANQUANTS', 'Veuillez remplir votre email et votre mot de passe.');
    return;
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    showToast('error', 'EMAIL INVALIDE', 'Le format de l\'adresse email n\'est pas valide.');
    return;
  }
  btn.innerHTML = '<span class="spin"></span>Connexion en cours...';
  btn.disabled = true;
  try {
    const formData = new URLSearchParams();
    formData.append('username', email);
    formData.append('password', password);
    const response = await fetch('https://api.xepay.finance/login', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: formData
    });
    const data = await response.json();
    if (data.requires_2fa) {
      awaitingTwoFa = true;
      twoFaEmail = data.email;
      twoFaWorkspaceId = data.workspace_id;
      twoFaPreAuthToken = data.pre_auth_token;
      document.getElementById('twofa-field').style.display = 'block';
      document.getElementById('email').disabled = true;
      document.getElementById('password').disabled = true;
      btn.innerHTML = 'Vérifier →';
      btn.disabled = false;
      showToast('info', 'VÉRIFICATION REQUISE', 'Entrez le code de votre application d\'authentification.', 4000);
      setTimeout(() => document.getElementById('twofa-code').focus(), 100);
      return;
    }
    // Plus de jeton dans le corps de la réponse : la session vit dans des
    // cookies HttpOnly posés par le serveur (Set-Cookie sur cette même
    // réponse). response.ok + account_id valident juste que la connexion
    // a réussi.
    if (response.ok && data.account_id) {
      finalizeLogin(email, data.workspace_id, data.account_id);
    } else {
      showToast('error', 'ACCÈS REFUSÉ', 'Email ou mot de passe incorrect. Vérifiez vos identifiants.');
      btn.innerHTML = 'Se connecter →';
      btn.disabled = false;
    }
  } catch (err) {
    showToast('error', 'ERREUR SERVEUR', 'Impossible de joindre le serveur. Réessayez dans quelques instants.');
    btn.innerHTML = 'Se connecter →';
    btn.disabled = false;
  }
}
async function verifyTwoFaCode() {
  const btn = document.getElementById('authSubmitBtn');
  const code = document.getElementById('twofa-code').value.trim();
  if (!code || code.length !== 6) {
    showToast('warning', 'CODE INVALIDE', 'Entrez un code à 6 chiffres.');
    return;
  }
  btn.innerHTML = '<span class="spin"></span>Vérification...';
  btn.disabled = true;
  try {
    const response = await fetch('https://api.xepay.finance/auth/2fa/verify-login', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: twoFaEmail, code, pre_auth_token: twoFaPreAuthToken })
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || 'Code incorrect');
    }
    finalizeLogin(twoFaEmail, data.workspace_id, data.account_id);
  } catch (error) {
    showToast('error', 'CODE INCORRECT', error.message);
    btn.innerHTML = 'Vérifier →';
    btn.disabled = false;
    document.getElementById('twofa-code').value = '';
    document.getElementById('twofa-code').focus();
  }
}
function finalizeLogin(email, workspaceId, accountId) {
  const btn = document.getElementById('authSubmitBtn');
  // Le cookie de session (HttpOnly) a déjà été posé par la réponse du
  // serveur : on ne garde en localStorage que l'indicateur local "une
  // session a été établie" (lu par state.js:isAuthenticated, jamais la
  // source de vérité) + des informations non sensibles.
  localStorage.setItem('has_session', '1');
  localStorage.setItem('email', email);
  if (workspaceId) localStorage.setItem('workspace_id', workspaceId);
  btn.classList.add('success');
  btn.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" style="vertical-align:middle;margin-right:6px"><path d="M20 6L9 17l-5-5" stroke="#000" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
    Connecté — Redirection...
  `;
  showToast('success', 'CONNEXION RÉUSSIE', 'Bienvenue sur votre dashboard Xepay.', 3000);
  setTimeout(() => {
    // "next" (ajouté le 2026-11-27, voir log_middleware.py) : présent
    // uniquement quand cette page a été ouverte après une redirection
    // automatique depuis une route API protégée atteinte par
    // navigation directe (ex. /shopify/install avec une session
    // expirée) - renvoie vers cette même destination une fois
    // connecté, plutôt que sur le tableau de bord nu. Re-validé ICI
    // (jamais fait confiance au contenu de l'URL tel quel, même si
    // notre propre middleware ne génère que des valeurs sûres) :
    // doit commencer EXACTEMENT par le domaine de l'API - anti
    // open-redirect, un lien "login.html?next=https://evil.com/..."
    // forgé et partagé ne doit jamais pouvoir rediriger ailleurs après
    // une connexion réelle.
    const next = new URLSearchParams(window.location.search).get('next');
    if (next && next.startsWith('https://api.xepay.finance/')) {
      window.location.href = next;
      return;
    }
    window.location.href = accountId
      ? `https://app.xepay.finance/dashboard.html?account_id=${accountId}`
      : `https://app.xepay.finance/dashboard.html`;
  }, 1200);
}

// Jeton d'invitation (?token=... dans l'URL, voir GET /invites/accept qui
// redirige ici - désormais vers /login.html?mode=signup&token=..., voir
// backend/routes/users.py - pour un email pas encore inscrit). Transmis
// tel quel au signup classique et au signup Google.
const INVITE_TOKEN = new URLSearchParams(window.location.search).get('token') || null;

async function signup() {
  const btn = document.getElementById('authSubmitBtn');
  const email = document.getElementById('email').value.trim();
  const password = document.getElementById('password').value;

  if (!email || !password) {
    showToast('warning', 'CHAMPS MANQUANTS', 'Veuillez remplir votre email et votre mot de passe.');
    return;
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    showToast('error', 'EMAIL INVALIDE', 'Le format de l\'adresse email n\'est pas valide.');
    return;
  }
  if (password.length < 8) {
    showToast('warning', 'MOT DE PASSE TROP COURT', 'Le mot de passe doit contenir au moins 8 caractères.');
    return;
  }
  if (!termsAccepted) {
    showToast('info', 'CONDITIONS REQUISES', 'Veuillez accepter les conditions d\'utilisation pour continuer.');
    return;
  }
  btn.innerHTML = '<span class="spin"></span>Création en cours...';
  btn.disabled = true;
  try {
    const response = await fetch('https://api.xepay.finance/signup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(INVITE_TOKEN ? { email, password, invite_token: INVITE_TOKEN } : { email, password })
    });
    let data = null;
    try { data = await response.json() } catch (e) { console.error('JSON error', e) }
    if (!data) {
      showToast('error', 'ERREUR SERVEUR', 'Réponse vide du serveur. Réessayez.');
      btn.innerHTML = 'Créer mon compte →'; btn.disabled = false; return;
    }
    if (data.success) {
      btn.classList.add('success');
      btn.innerHTML = `
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" style="vertical-align:middle;margin-right:6px"><path d="M20 6L9 17l-5-5" stroke="#000" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        Compte créé — Redirection...
      `;
      showToast('success', 'COMPTE CRÉÉ', 'Bienvenue sur Xepay ! Redirection vers la connexion...', 3500);
      setTimeout(() => { switchMode(null, 'login'); }, 1400);
    } else {
      showToast('error', 'ERREUR INSCRIPTION', data.message || 'Une erreur est survenue. Réessayez.');
      btn.innerHTML = 'Créer mon compte →'; btn.disabled = false;
    }
  } catch (err) {
    console.error(err);
    showToast('error', 'ERREUR SERVEUR', 'Impossible de joindre le serveur. Réessayez dans quelques instants.');
    btn.innerHTML = 'Créer mon compte →'; btn.disabled = false;
  }
}

document.addEventListener('keydown', e => { if (e.key === 'Enter') handleSubmit(); });

const GOOGLE_BTN_IDLE_HTML = `
  <div class="google-g">
    <img src="https://developers.google.com/identity/images/g-logo.png" alt="G">
  </div>
  Continuer avec Google
`;
// Widget Google Identity Services (GIS) — google.accounts.oauth2.initCodeClient
// en ux_mode:'popup'. GIS gère lui-même le popup Google ; le résultat
// (authorization code) arrive directement dans un callback JS, jamais via
// une redirection vers /auth/google/callback. Le code est envoyé en JSON
// à /auth/google/exchange (réutilise exactement la même logique
// _exchange_google_code, backend/routes/users.py, que ce soit un login ou
// un signup - l'endpoint crée le compte lui-même si l'email Google ne
// correspond à personne).
let googleCodeClient = null;
function getGoogleCodeClient() {
  if (googleCodeClient) return googleCodeClient;
  if (!window.google || !window.google.accounts || !window.google.accounts.oauth2) return null;
  googleCodeClient = google.accounts.oauth2.initCodeClient({
    client_id: '366389455040-q0iie187c1ok621vbcl3vkuflib3fvgf.apps.googleusercontent.com',
    scope: 'openid email profile',
    ux_mode: 'popup',
    callback: handleGoogleCodeResponse,
    error_callback: handleGoogleCodeError,
  });
  return googleCodeClient;
}

function resetGoogleBtn() {
  const btn = document.getElementById('btnGoogle');
  btn.classList.remove('loading');
  btn.innerHTML = GOOGLE_BTN_IDLE_HTML;
}

function loginWithGoogle() {
  const btn = document.getElementById('btnGoogle');
  const client = getGoogleCodeClient();
  if (!client) {
    showToast('error', 'GOOGLE INDISPONIBLE', 'Le service Google n\'a pas pu se charger. Réessayez.');
    return;
  }
  btn.classList.add('loading');
  const verb = currentMode() === 'signup' ? 'Inscription' : 'Connexion';
  btn.innerHTML = `<span class="spin" style="border-color:rgba(255,255,255,.15);border-top-color:rgba(255,255,255,.7)"></span>${verb} avec Google...`;
  client.requestCode();
}

function handleGoogleCodeError(err) {
  resetGoogleBtn();
  // "popup_closed" / "popup_failed_to_open" : l'utilisateur a juste annulé,
  // pas la peine d'afficher une erreur dans ce cas.
  if (err && err.type && err.type.indexOf('popup') === -1) {
    showToast('error', 'GOOGLE AUTH', 'La connexion avec Google a échoué.');
  }
}

async function handleGoogleCodeResponse(response) {
  if (response.error) {
    resetGoogleBtn();
    showToast('error', 'GOOGLE AUTH', 'La connexion avec Google a échoué.');
    return;
  }
  try {
    const body = { code: response.code, redirect_uri: window.location.origin };
    if (currentMode() === 'signup' && INVITE_TOKEN) body.invite_token = INVITE_TOKEN;
    const res = await fetch('https://api.xepay.finance/auth/google/exchange', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || 'Échec de la connexion Google');
    }
    if (data.requires_2fa) {
      // Compte existant (email Google déjà utilisé) protégé par la 2FA -
      // affiché en page quel que soit le mode de départ, plus besoin de
      // rediriger vers /login comme avant la fusion (signup n'avait pas
      // cette UI sur sa propre page).
      resetGoogleBtn();
      switchMode(null, 'login');
      awaitingTwoFa = true;
      twoFaEmail = data.email;
      twoFaWorkspaceId = data.workspace_id;
      twoFaPreAuthToken = data.pre_auth_token;
      document.getElementById('twofa-field').style.display = 'block';
      document.getElementById('email').value = twoFaEmail;
      document.getElementById('email').disabled = true;
      document.getElementById('password').disabled = true;
      document.querySelector('.btn-google').style.display = 'none';
      document.getElementById('authSubmitBtn').innerHTML = 'Vérifier →';
      showToast('info', 'VÉRIFICATION REQUISE', 'Entrez le code de votre application d\'authentification.', 4000);
      setTimeout(() => document.getElementById('twofa-code').focus(), 100);
      return;
    }
    localStorage.setItem('has_session', '1');
    localStorage.setItem('email', data.email);
    if (data.workspace_id) localStorage.setItem('workspace_id', data.workspace_id);
    const btn = document.getElementById('btnGoogle');
    btn.classList.add('success');
    btn.innerHTML = `
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" style="vertical-align:middle;margin-right:6px"><path d="M20 6L9 17l-5-5" stroke="#000" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
      ${currentMode() === 'signup' ? 'Compte créé' : 'Connecté'} — Redirection...
    `;
    finalizeLogin(data.email, data.workspace_id, data.account_id);
  } catch (err) {
    resetGoogleBtn();
    showToast('error', 'ERREUR GOOGLE', err.message || 'Impossible de terminer l\'opération avec Google.');
  }
}

window.addEventListener('DOMContentLoaded', () => {
  applyModeChrome(currentMode());
  const params = new URLSearchParams(window.location.search);
  if (params.get('requires_2fa') === 'true') {
    document.documentElement.dataset.mode = 'login';
    applyModeChrome('login');
    awaitingTwoFa = true;
    twoFaEmail = params.get('email');
    twoFaWorkspaceId = params.get('workspace_id');
    document.getElementById('twofa-field').style.display = 'block';
    document.getElementById('email').value = twoFaEmail;
    document.getElementById('email').disabled = true;
    document.getElementById('password').disabled = true;
    document.querySelector('.btn-google').style.display = 'none';
    document.getElementById('authSubmitBtn').innerHTML = 'Vérifier →';
    showToast('info', 'VÉRIFICATION REQUISE', 'Entrez le code de votre application d\'authentification.', 4000);
    setTimeout(() => document.getElementById('twofa-code').focus(), 100);
  }
});
window.addEventListener('load', () => {
  if (new URLSearchParams(window.location.search).get('requires_2fa') === 'true') return;
  setTimeout(() => {
    const msg = currentMode() === 'signup'
      ? 'Créez votre compte pour accéder à votre dashboard.'
      : 'Connectez-vous pour accéder à votre dashboard.';
    showToast('info', 'XEPAY', msg, 5000);
  }, 800);
});
