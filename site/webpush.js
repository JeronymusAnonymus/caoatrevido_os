// Web Push sender for the browser (VAPID + RFC 8291 aes128gcm).
//
// Port of cao_atrevido_os/caoatrevido_os/webpush.py to WebCrypto,
// so a signed-in page can push to its owner's own phone
// subscription the same way the OS does (entry warnings and
// site sign-in approval requests). Pure module: no imports, no
// DOM, no Firebase — the caller reads users/{uid}/settings/push
// and passes the document fields in.
//
// Stored shapes (written by enableNotifications in site/app/app.js,
// all base64url without padding):
//   endpoint        push service URL of the subscription
//   p256dh          subscription public key, raw uncompressed
//                   P-256 point (65 bytes, first byte 0x04)
//   auth            subscription auth secret (16+ bytes)
//   vapidPublicKey  per-user VAPID public key, raw uncompressed
//                   P-256 point (65 bytes, first byte 0x04)
//   vapidPrivateKey ONLY the JWK "d" component of the VAPID
//                   keypair (32 bytes) — no x/y, no PKCS8. The
//                   public point is re-derived from d below so
//                   the key can be imported as a JWK.
//
// Everything is best-effort by design, like the Python sender: a
// failed push must never block the action that triggered it, so
// callers catch every exception. HTTP error statuses (404/410 =
// subscription gone) are returned, not thrown.
//
// Honest limit: this runs in the browser, so the POST to the push
// service is subject to CORS. Push services are not required to
// send CORS headers; where they do not, fetch rejects and no
// status is readable. The encryption and signing are identical
// either way — only delivery from a page may be refused.

const VAPID_SUBJECT = "https://caoos.netlify.app";
const VAPID_EXPIRES_IN_SECONDS = 12 * 60 * 60;
const PUSH_TTL_SECONDS = 300;
// aes128gcm record size declared in the payload header. The
// payload is one small JSON document, far below this.
const RECORD_SIZE = 4096;
const AES_GCM_TAG_BYTES = 16;

// P-256 domain parameters, needed to re-derive the public point
// from the stored private "d" (WebCrypto cannot import a bare d).
const P256_P =
  0xffffffff00000001000000000000000000000000ffffffffffffffffffffffffn;
const P256_A = P256_P - 3n;
const P256_GX =
  0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296n;
const P256_GY =
  0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5n;
const P256_ORDER =
  0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551n;

const textEncoder = new TextEncoder();

function subtleCrypto() {
  const subtle = globalThis.crypto && globalThis.crypto.subtle;
  if (!subtle) {
    throw new Error("WebCrypto indisponível (é preciso um contexto seguro).");
  }
  return subtle;
}

export function base64UrlToBytes(text) {
  if (typeof text !== "string") {
    throw new Error("Chave de notificações inválida.");
  }
  const trimmed = text.trim();
  if (
    trimmed.length === 0 ||
    trimmed.length % 4 === 1 ||
    !/^[A-Za-z0-9_-]+={0,2}$/.test(trimmed)
  ) {
    throw new Error("Chave de notificações inválida.");
  }
  const padded = trimmed + "=".repeat((4 - (trimmed.length % 4)) % 4);
  let binary;
  try {
    binary = atob(padded.replace(/-/g, "+").replace(/_/g, "/"));
  } catch (error) {
    throw new Error("Chave de notificações inválida.");
  }
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}

export function bytesToBase64Url(bytes) {
  const view =
    bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let binary = "";
  const chunkSize = 0x8000;
  for (let index = 0; index < view.length; index += chunkSize) {
    binary += String.fromCharCode.apply(
      null,
      view.subarray(index, index + chunkSize)
    );
  }
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function concatBytes(parts) {
  const total = parts.reduce((sum, part) => sum + part.length, 0);
  const joined = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) {
    joined.set(part, offset);
    offset += part.length;
  }
  return joined;
}

function bytesToBigInt(bytes) {
  let value = 0n;
  for (const byte of bytes) value = (value << 8n) | BigInt(byte);
  return value;
}

function bigIntTo32Bytes(value) {
  const bytes = new Uint8Array(32);
  let remaining = value;
  for (let index = 31; index >= 0; index -= 1) {
    bytes[index] = Number(remaining & 0xffn);
    remaining >>= 8n;
  }
  return bytes;
}

function mod(value) {
  const result = value % P256_P;
  return result >= 0n ? result : result + P256_P;
}

function modInverse(value) {
  // Extended Euclidean algorithm; P256_P is prime and value is
  // never a multiple of it for points on the curve.
  let [oldR, r] = [mod(value), P256_P];
  let [oldS, s] = [1n, 0n];
  while (r !== 0n) {
    const quotient = oldR / r;
    [oldR, r] = [r, oldR - quotient * r];
    [oldS, s] = [s, oldS - quotient * s];
  }
  if (oldR !== 1n) {
    throw new Error("Chave privada de notificações inválida.");
  }
  return mod(oldS);
}

// Affine point arithmetic; null is the point at infinity. Only
// used once per push to rebuild the VAPID public point from d,
// so clarity beats speed here.
function pointDouble(point) {
  if (point === null || point.y === 0n) return null;
  const slope = mod(
    (3n * point.x * point.x + P256_A) * modInverse(2n * point.y)
  );
  const x = mod(slope * slope - 2n * point.x);
  const y = mod(slope * (point.x - x) - point.y);
  return { x, y };
}

function pointAdd(left, right) {
  if (left === null) return right;
  if (right === null) return left;
  if (left.x === right.x) {
    if (mod(left.y + right.y) === 0n) return null;
    return pointDouble(left);
  }
  const slope = mod((right.y - left.y) * modInverse(right.x - left.x));
  const x = mod(slope * slope - left.x - right.x);
  const y = mod(slope * (left.x - x) - left.y);
  return { x, y };
}

// Raw uncompressed public point (0x04 || x || y) for a private d.
function publicPointFromPrivate(privateBytes) {
  if (privateBytes.length !== 32) {
    throw new Error("Chave privada de notificações inválida.");
  }
  const scalar = bytesToBigInt(privateBytes);
  if (scalar < 1n || scalar >= P256_ORDER) {
    throw new Error("Chave privada de notificações inválida.");
  }
  let result = null;
  let addend = { x: P256_GX, y: P256_GY };
  let remaining = scalar;
  while (remaining > 0n) {
    if (remaining & 1n) result = pointAdd(result, addend);
    addend = pointDouble(addend);
    remaining >>= 1n;
  }
  if (result === null) {
    throw new Error("Chave privada de notificações inválida.");
  }
  return concatBytes([
    new Uint8Array([0x04]),
    bigIntTo32Bytes(result.x),
    bigIntTo32Bytes(result.y),
  ]);
}

function endpointAudience(endpoint) {
  let url;
  try {
    url = new URL(endpoint);
  } catch (error) {
    throw new Error("Endpoint de notificações inválido.");
  }
  if (url.protocol !== "https:" || !url.host) {
    throw new Error("Endpoint de notificações inválido.");
  }
  // The audience is the push service origin, never the full
  // endpoint URL (which contains the subscription secret path).
  return url.origin;
}

export async function buildVapidJwt(endpoint, vapidPrivateKey) {
  const audience = endpointAudience(endpoint);
  const privateBytes = base64UrlToBytes(vapidPrivateKey);
  const publicPoint = publicPointFromPrivate(privateBytes);
  const header = { typ: "JWT", alg: "ES256" };
  const claims = {
    aud: audience,
    exp: Math.floor(Date.now() / 1000) + VAPID_EXPIRES_IN_SECONDS,
    sub: VAPID_SUBJECT,
  };
  const signingInput =
    bytesToBase64Url(textEncoder.encode(JSON.stringify(header))) +
    "." +
    bytesToBase64Url(textEncoder.encode(JSON.stringify(claims)));
  const key = await subtleCrypto().importKey(
    "jwk",
    {
      kty: "EC",
      crv: "P-256",
      x: bytesToBase64Url(publicPoint.subarray(1, 33)),
      y: bytesToBase64Url(publicPoint.subarray(33, 65)),
      d: bytesToBase64Url(privateBytes),
      ext: false,
      key_ops: ["sign"],
    },
    { name: "ECDSA", namedCurve: "P-256" },
    false,
    ["sign"]
  );
  // WebCrypto ECDSA signatures are already raw r||s, as JWS
  // ES256 requires (the Python sender converts from DER).
  const signature = await subtleCrypto().sign(
    { name: "ECDSA", hash: "SHA-256" },
    key,
    textEncoder.encode(signingInput)
  );
  return signingInput + "." + bytesToBase64Url(new Uint8Array(signature));
}

async function hkdf(secret, salt, info, length) {
  const key = await subtleCrypto().importKey(
    "raw",
    secret,
    { name: "HKDF" },
    false,
    ["deriveBits"]
  );
  const bits = await subtleCrypto().deriveBits(
    { name: "HKDF", hash: "SHA-256", salt, info },
    key,
    length * 8
  );
  return new Uint8Array(bits);
}

// RFC 8291 aes128gcm encryption, mirroring encrypt_payload in
// webpush.py: ephemeral ECDH, HKDF bound to the auth secret and
// both public keys, one record with a 0x02 padding delimiter.
async function encryptPayload(plaintext, p256dh, auth) {
  const uaPublic = base64UrlToBytes(p256dh);
  const authSecret = base64UrlToBytes(auth);
  if (uaPublic.length !== 65 || uaPublic[0] !== 0x04) {
    throw new Error("Chave pública da subscrição inválida.");
  }
  if (authSecret.length < 16) {
    throw new Error("Segredo de autenticação da subscrição inválido.");
  }
  if (plaintext.length + 1 + AES_GCM_TAG_BYTES > RECORD_SIZE) {
    throw new Error("Notificação demasiado grande.");
  }
  const subtle = subtleCrypto();
  let uaKey;
  try {
    uaKey = await subtle.importKey(
      "raw",
      uaPublic,
      { name: "ECDH", namedCurve: "P-256" },
      false,
      []
    );
  } catch (error) {
    throw new Error("Chave pública da subscrição inválida.");
  }
  const ephemeral = await subtle.generateKey(
    { name: "ECDH", namedCurve: "P-256" },
    true,
    ["deriveBits"]
  );
  const asPublic = new Uint8Array(
    await subtle.exportKey("raw", ephemeral.publicKey)
  );
  const shared = new Uint8Array(
    await subtle.deriveBits(
      { name: "ECDH", public: uaKey },
      ephemeral.privateKey,
      256
    )
  );
  const keyInfo = concatBytes([
    textEncoder.encode("WebPush: info\0"),
    uaPublic,
    asPublic,
  ]);
  const ikm = await hkdf(shared, authSecret, keyInfo, 32);
  const salt = globalThis.crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(
    ikm,
    salt,
    textEncoder.encode("Content-Encoding: aes128gcm\0"),
    16
  );
  const nonce = await hkdf(
    ikm,
    salt,
    textEncoder.encode("Content-Encoding: nonce\0"),
    12
  );
  const aesKey = await subtle.importKey(
    "raw",
    cek,
    { name: "AES-GCM" },
    false,
    ["encrypt"]
  );
  const record = concatBytes([plaintext, new Uint8Array([0x02])]);
  const ciphertext = new Uint8Array(
    await subtle.encrypt(
      { name: "AES-GCM", iv: nonce, tagLength: AES_GCM_TAG_BYTES * 8 },
      aesKey,
      record
    )
  );
  const recordSize = new Uint8Array(4);
  new DataView(recordSize.buffer).setUint32(0, RECORD_SIZE, false);
  const header = concatBytes([
    salt,
    recordSize,
    new Uint8Array([asPublic.length]),
    asPublic,
  ]);
  return concatBytes([header, ciphertext]);
}

export async function sendWebPush(pushSettings, payload) {
  if (!pushSettings || typeof pushSettings !== "object") {
    throw new Error("Definições de notificações inválidas.");
  }
  const { endpoint, p256dh, auth, vapidPublicKey, vapidPrivateKey } =
    pushSettings;
  for (const field of [
    endpoint,
    p256dh,
    auth,
    vapidPublicKey,
    vapidPrivateKey,
  ]) {
    if (typeof field !== "string" || field.trim() === "") {
      throw new Error("Definições de notificações inválidas.");
    }
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new Error("Notificação inválida.");
  }
  const plaintext = textEncoder.encode(JSON.stringify(payload));

  // The stored public key must be the pair of the stored private
  // d; a mismatch would only earn a 401 from the push service.
  const vapidPublic = base64UrlToBytes(vapidPublicKey);
  if (vapidPublic.length !== 65 || vapidPublic[0] !== 0x04) {
    throw new Error("Chave pública de notificações inválida.");
  }
  const derivedPublic = publicPointFromPrivate(
    base64UrlToBytes(vapidPrivateKey)
  );
  if (!vapidPublic.every((byte, index) => byte === derivedPublic[index])) {
    throw new Error("Chave pública de notificações inválida.");
  }

  const token = await buildVapidJwt(endpoint, vapidPrivateKey);
  const body = await encryptPayload(plaintext, p256dh, auth);
  if (typeof globalThis.fetch !== "function") {
    throw new Error("Não foi possível enviar a notificação.");
  }
  let response;
  try {
    response = await globalThis.fetch(endpoint, {
      method: "POST",
      headers: {
        Authorization:
          "vapid t=" + token + ", k=" + bytesToBase64Url(vapidPublic),
        "Content-Encoding": "aes128gcm",
        "Content-Type": "application/octet-stream",
        TTL: String(PUSH_TTL_SECONDS),
        Urgency: "high",
      },
      body,
    });
  } catch (error) {
    const failure = new Error("Não foi possível enviar a notificação.");
    failure.cause = error;
    throw failure;
  }
  return response.status;
}

// ------------------------------------------------------------------
// Push relay client (Puter Worker, 2026-12-15, Miguel approved
// "publicar o relay no Puter e ligar a app").
//
// Why: the direct browser POST above is refused by CORS by push
// services that send no CORS headers (Apple, confirmed live
// 2026-12-14 22:30) — so a friend sending a DM from the app could
// not ring the recipient's phone. The relay is a tiny server-side
// worker (no CORS there) that forwards exactly one Web Push. The
// caller sends their Firebase ID token; the worker uses it only to
// read users/{targetUid}/settings/push, so the existing Firestore
// rules decide access (owner, or accepted friend with friendPush
// on) — if the rules refuse, the worker sends nothing. The
// recipient's VAPID private key exists only in that request's
// memory in the worker (the same exposure the friend's browser
// already has under "amigos com acesso"); it is never stored or
// logged there, and this client never sees it at all on the relay
// path.
//
// The relay URL is NOT hardcoded here (URL policy): it lives in a
// data-push-relay attribute in the HTML and the caller passes it
// in, like every other external address.
//
// Honest states, never throws (best-effort like sendWebPush):
//   { ok: true,  state: "accepted", status, pushStatus }
//   { ok: false, state: "refused",  status, reason }
//       the rules / toggle / push service said no — retrying the
//       same way will not help, but the direct browser send is
//       still worth trying as a fallback (relay misconfiguration
//       must not lose a notification the old path would deliver).
//   { ok: false, state: "error",    status?, reason }
//       network failure, timeout, relay down or not published
//       yet, malformed answer — fall back to the direct send,
//       then to the inbox + recipient OS poller.
// Callers mark an inbox entry notifiedAt ONLY on "accepted".
const PUSH_RELAY_TIMEOUT_MS = 8000;

// credential: the caller's Firebase ID token string, or the
// signed-in user object itself (its getIdToken() is called
// here, so site/app code never handles the raw value).
export async function sendPushViaRelay(relayUrl, credential, targetUid, payload) {
  const fail = (state, reason, status) => ({
    ok: false,
    state,
    reason,
    ...(status === undefined ? {} : { status }),
  });
  let url;
  try {
    url = new URL(relayUrl);
  } catch (error) {
    return fail("error", "relay-url");
  }
  if (url.protocol !== "https:") return fail("error", "relay-url");
  let idToken = credential;
  if (idToken && typeof idToken === "object") {
    try {
      idToken =
        typeof idToken.getIdToken === "function"
          ? await idToken.getIdToken()
          : "";
    } catch (error) {
      return fail("error", "sem-token");
    }
  }
  if (typeof idToken !== "string" || idToken.trim() === "") {
    return fail("error", "sem-token");
  }
  if (typeof targetUid !== "string" || targetUid.trim() === "") {
    return fail("error", "pedido");
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return fail("error", "pedido");
  }
  if (typeof globalThis.fetch !== "function") {
    return fail("error", "sem-rede");
  }
  let response;
  try {
    const controller =
      typeof AbortController === "function" ? new AbortController() : null;
    const timer = controller
      ? setTimeout(() => controller.abort(), PUSH_RELAY_TIMEOUT_MS)
      : null;
    try {
      response = await globalThis.fetch(url.href, {
        method: "POST",
        headers: {
          Authorization: "Bearer " + idToken,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ targetUid, payload }),
        ...(controller ? { signal: controller.signal } : {}),
      });
    } finally {
      if (timer) clearTimeout(timer);
    }
  } catch (error) {
    // Relay not published yet, offline, timeout, CORS: all the
    // same to the caller — fall back, never block the message.
    return fail("error", "sem-rede");
  }
  let answer = null;
  try {
    answer = await response.json();
  } catch (error) {
    answer = null;
  }
  if (response.status === 200 && answer && answer.ok === true) {
    return {
      ok: true,
      state: "accepted",
      status: response.status,
      pushStatus:
        typeof answer.status === "number" ? answer.status : undefined,
    };
  }
  const reason =
    answer && typeof answer.reason === "string" ? answer.reason : "";
  // The worker reached a decision: rules/toggle refused
  // (sem-acesso, desligado, origem, sem-token) or the push
  // service itself refused (200 with ok:false + its status).
  if (
    reason === "sem-acesso" ||
    reason === "desligado" ||
    reason === "origem" ||
    reason === "sem-token" ||
    (response.status === 200 && answer && answer.ok === false)
  ) {
    return fail(
      "refused",
      reason || "push-" + (answer && answer.status),
      response.status
    );
  }
  return fail("error", reason || "relay", response.status);
}
