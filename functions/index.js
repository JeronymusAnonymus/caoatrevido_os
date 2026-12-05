"use strict";

const { getApps, initializeApp } = require("firebase-admin/app");
const { getAuth } = require("firebase-admin/auth");
const { onRequest } = require("firebase-functions/v2/https");
const { defineSecret, defineString } = require("firebase-functions/params");
const {
  GitHubPublishError,
  PackageValidationError,
  isAuthorizedAdmin,
  publishPackage,
  validatePackagePayload,
} = require("./appstore_publisher");

if (getApps().length === 0) {
  initializeApp();
}

const githubToken = defineSecret("APPSTORE_GITHUB_TOKEN");
const adminEmail = defineString("APPSTORE_ADMIN_EMAIL");

exports.publishAppStorePackage = onRequest(
  {
    region: "us-central1",
    timeoutSeconds: 300,
    memory: "1GiB",
    maxInstances: 1,
    secrets: [githubToken],
  },
  async (request, response) => {
    if (request.method !== "POST") {
      response.status(405).json({ error: "Usa POST para publicar um pacote." });
      return;
    }
    const rawSize = Buffer.isBuffer(request.rawBody)
      ? request.rawBody.length
      : Number(request.headers["content-length"] || 0);
    if (rawSize > 29 * 1024 * 1024) {
      response.status(413).json({ error: "O pacote enviado excede o limite." });
      return;
    }
    const authorization = request.get("authorization") || "";
    const tokenMatch = /^Bearer\s+(.+)$/i.exec(authorization);
    if (!tokenMatch) {
      response.status(401).json({ error: "Inicia sessão no Firebase." });
      return;
    }
    let identity;
    try {
      identity = await getAuth().verifyIdToken(tokenMatch[1]);
    } catch {
      response.status(401).json({ error: "A sessão Firebase é inválida ou expirou." });
      return;
    }

    const configuredAdmin = adminEmail.value().trim().toLowerCase();
    if (!isAuthorizedAdmin(identity, configuredAdmin)) {
      response.status(403).json({
        error: "A publicação está reservada à conta admin verificada.",
      });
      return;
    }
    if (!request.is("application/json") || !request.body) {
      response.status(400).json({ error: "O pedido tem de conter JSON." });
      return;
    }

    try {
      const appPackage = validatePackagePayload(request.body);
      const result = await publishPackage(appPackage, githubToken.value());
      response.status(200).json(result);
    } catch (error) {
      const status =
        error instanceof PackageValidationError
          ? 400
          : error instanceof GitHubPublishError
            ? error.statusCode
            : 500;
      if (status === 500) {
        console.error("App Store publication failed:", error.message);
      }
      response.status(status).json({
        error:
          status === 500
            ? "Erro interno ao publicar o pacote; consulta os logs da Function."
            : error instanceof Error
              ? error.message
              : "Não foi possível publicar o pacote.",
      });
    }
  },
);
