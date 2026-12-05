"use strict";

const APP_ID_PATTERN = /^[a-z0-9][a-z0-9_-]{0,63}$/;
const WINDOWS_RESERVED_NAMES = new Set([
  "aux",
  "con",
  "nul",
  "prn",
  ...Array.from({ length: 9 }, (_, index) => "com" + (index + 1)),
  ...Array.from({ length: 9 }, (_, index) => "lpt" + (index + 1)),
]);
const DEPENDENCY_PATTERN =
  /^[A-Za-z0-9][A-Za-z0-9_.-]*(?:[<>=!~]=?[A-Za-z0-9][A-Za-z0-9_.-]*)?$/;
const APP_STORE_REPOSITORY = "JeronymusAnonymus/ca-os-appstore";
const APP_STORE_BRANCH = "main";
const MAX_FILE_BYTES = 10 * 1024 * 1024;
const MAX_MANIFEST_BYTES = 2 * 1024 * 1024;
const MAX_PACKAGE_BYTES = 20 * 1024 * 1024;
const MAX_APP_FILES = 50;

class PackageValidationError extends Error {}

class GitHubPublishError extends Error {
  constructor(message, statusCode = 502) {
    super(message);
    this.statusCode = statusCode;
  }
}

function isValidAppId(value) {
  return APP_ID_PATTERN.test(value) && !WINDOWS_RESERVED_NAMES.has(value);
}

function isAuthorizedAdmin(identity, configuredAdmin) {
  return (
    typeof configuredAdmin === "string" &&
    configuredAdmin.trim() !== "" &&
    identity &&
    identity.email_verified === true &&
    typeof identity.email === "string" &&
    identity.email.toLowerCase() === configuredAdmin.trim().toLowerCase()
  );
}

function validateRelativePath(value) {
  if (
    typeof value !== "string" ||
    !value ||
    value.includes("\\") ||
    value.includes(":") ||
    value.startsWith("/") ||
    value.length > 240
  ) {
    throw new PackageValidationError("O manifesto contém um caminho inválido.");
  }
  const parts = value.split("/");
  if (
    parts.some(
      (part) =>
        !part ||
        part === "." ||
        part === ".." ||
        /[\u0000-\u001f\u007f-\u009f]/.test(part) ||
        /[<>:"|?*]/.test(part) ||
        part.endsWith(".") ||
        WINDOWS_RESERVED_NAMES.has(part.split(".", 1)[0].toLowerCase()),
    ) ||
    parts.join("/") !== value
  ) {
    throw new PackageValidationError("O manifesto contém um caminho não seguro.");
  }
  return value;
}

function decodeContent(encoded, maximumBytes, label) {
  if (
    typeof encoded !== "string" ||
    encoded.length > Math.ceil((maximumBytes * 4) / 3) + 4 ||
    !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(
      encoded,
    )
  ) {
    throw new PackageValidationError(label + " não é Base64 válido.");
  }
  const content = Buffer.from(encoded, "base64");
  if (
    content.length > maximumBytes ||
    content.toString("base64") !== encoded
  ) {
    throw new PackageValidationError(label + " excede o limite permitido.");
  }
  return content;
}

function validatePackagePayload(payload) {
  if (
    !payload ||
    typeof payload !== "object" ||
    typeof payload.appId !== "string" ||
    !isValidAppId(payload.appId)
  ) {
    throw new PackageValidationError("O ID da aplicação é inválido.");
  }
  const manifestBytes = decodeContent(
    payload.manifest,
    MAX_MANIFEST_BYTES,
    "O manifesto",
  );
  let manifest;
  try {
    manifest = JSON.parse(
      new TextDecoder("utf-8", { fatal: true }).decode(manifestBytes),
    );
  } catch {
    throw new PackageValidationError("O manifesto não contém JSON válido.");
  }
  if (
    !manifest ||
    typeof manifest !== "object" ||
    manifest.id !== payload.appId ||
    typeof manifest.version !== "string" ||
    !manifest.version.trim() ||
    manifest.version.length > 80 ||
    /[\u0000-\u001f\u007f]/.test(manifest.version) ||
    typeof manifest.entrypoint !== "string" ||
    !manifest.entrypoint.endsWith(".py") ||
    !Array.isArray(manifest.files) ||
    manifest.files.length === 0 ||
    manifest.files.length > MAX_APP_FILES
  ) {
    throw new PackageValidationError("Os campos do manifesto são inválidos.");
  }
  const declaredFiles = manifest.files.map(validateRelativePath);
  if (
    new Set(declaredFiles).size !== declaredFiles.length ||
    !declaredFiles.includes(manifest.entrypoint) ||
    declaredFiles.includes("manifest.json") ||
    declaredFiles.includes("caos_app_runtime.py")
  ) {
    throw new PackageValidationError(
      "A lista de ficheiros contém duplicados ou caminhos reservados.",
    );
  }
  if (
    (manifest.name !== undefined &&
      (typeof manifest.name !== "string" ||
        !manifest.name.trim() ||
        manifest.name.length > 80 ||
        /[\u0000-\u001f\u007f]/.test(manifest.name))) ||
    (manifest.description !== undefined &&
      (typeof manifest.description !== "string" ||
        !manifest.description.trim() ||
        manifest.description.length > 500 ||
        /[\u0000-\u001f\u007f]/.test(manifest.description)))
  ) {
    throw new PackageValidationError("O nome ou descrição da app é inválido.");
  }
  const dependencies = manifest.dependencies === undefined
    ? []
    : manifest.dependencies;
  if (
    !Array.isArray(dependencies) ||
    dependencies.some(
      (dependency) =>
        typeof dependency !== "string" ||
        !DEPENDENCY_PATTERN.test(dependency.trim()),
    )
  ) {
    throw new PackageValidationError("O manifesto contém dependências inválidas.");
  }
  if (!Array.isArray(payload.files) || payload.files.length !== declaredFiles.length) {
    throw new PackageValidationError(
      "Os ficheiros enviados não correspondem ao manifesto.",
    );
  }
  const files = new Map([["manifest.json", manifestBytes]]);
  let totalBytes = manifestBytes.length;
  for (const item of payload.files) {
    if (!item || typeof item !== "object") {
      throw new PackageValidationError("O pacote contém um ficheiro inválido.");
    }
    const path = validateRelativePath(item.path);
    if (!declaredFiles.includes(path) || files.has(path)) {
      throw new PackageValidationError(
        "Os ficheiros enviados não correspondem ao manifesto.",
      );
    }
    const content = decodeContent(item.content, MAX_FILE_BYTES, path);
    totalBytes += content.length;
    if (totalBytes > MAX_PACKAGE_BYTES) {
      throw new PackageValidationError("A app descomprimida excede 20 MiB.");
    }
    files.set(path, content);
  }
  if (declaredFiles.some((path) => !files.has(path))) {
    throw new PackageValidationError(
      "Falta um ficheiro declarado no manifesto.",
    );
  }
  return {
    appId: payload.appId,
    version: manifest.version.trim(),
    files,
  };
}

async function publishPackage(appPackage, token, fetchImpl = fetch) {
  const api = async (method, path, body) => {
    const response = await fetchImpl("https://api.github.com" + path, {
      method,
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
      signal: AbortSignal.timeout(30000),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message =
        response.status === 403 || response.status === 404
          ? "GitHub recusou a publicação; verifica o acesso de escrita ao repo."
          : response.status === 422
            ? "A branch mudou ou rejeitou a publicação; atualiza e tenta novamente."
            : "O GitHub não conseguiu publicar o pacote (HTTP " +
              response.status +
              ").";
      throw new GitHubPublishError(message, 502);
    }
    return result;
  };

  const repositoryPath = "/repos/" + APP_STORE_REPOSITORY;
  const reference = await api(
    "GET",
    repositoryPath + "/git/ref/heads/" + APP_STORE_BRANCH,
  );
  const parentSha = reference.object && reference.object.sha;
  if (typeof parentSha !== "string" || !/^[0-9a-f]{40}$/i.test(parentSha)) {
    throw new GitHubPublishError("O GitHub devolveu uma referência inválida.");
  }
  const parent = await api(
    "GET",
    repositoryPath + "/git/commits/" + parentSha,
  );
  const baseTree = parent.tree && parent.tree.sha;
  if (typeof baseTree !== "string" || !/^[0-9a-f]{40}$/i.test(baseTree)) {
    throw new GitHubPublishError("O GitHub devolveu uma árvore inválida.");
  }
  const oldTree = await api(
    "GET",
    repositoryPath + "/git/trees/" + baseTree + "?recursive=1",
  );
  if (oldTree.truncated === true || !Array.isArray(oldTree.tree)) {
    throw new GitHubPublishError("Não foi possível verificar os ficheiros atuais.");
  }

  const prefix = "apps/" + appPackage.appId + "/";
  const treeEntries = [];
  const newPaths = new Set(
    [...appPackage.files.keys()].map((path) => prefix + path),
  );
  for (const oldEntry of oldTree.tree) {
    if (
      typeof oldEntry.path === "string" &&
      oldEntry.path.startsWith(prefix) &&
      oldEntry.type === "blob" &&
      !newPaths.has(oldEntry.path)
    ) {
      treeEntries.push({
        path: oldEntry.path,
        mode: "100644",
        type: "blob",
        sha: null,
      });
    }
  }
  for (const [path, content] of appPackage.files) {
    const blob = await api("POST", repositoryPath + "/git/blobs", {
      content: content.toString("base64"),
      encoding: "base64",
    });
    if (typeof blob.sha !== "string" || !/^[0-9a-f]{40}$/i.test(blob.sha)) {
      throw new GitHubPublishError("O GitHub não criou um blob válido.");
    }
    treeEntries.push({
      path: prefix + path,
      mode: "100644",
      type: "blob",
      sha: blob.sha,
    });
  }
  const tree = await api("POST", repositoryPath + "/git/trees", {
    base_tree: baseTree,
    tree: treeEntries,
  });
  const commit = await api("POST", repositoryPath + "/git/commits", {
    message: "Publish app " + appPackage.appId + " v" + appPackage.version,
    tree: tree.sha,
    parents: [parentSha],
  });
  if (typeof commit.sha !== "string" || !/^[0-9a-f]{40}$/i.test(commit.sha)) {
    throw new GitHubPublishError("O GitHub não criou um commit válido.");
  }
  await api("PATCH", repositoryPath + "/git/refs/heads/" + APP_STORE_BRANCH, {
    sha: commit.sha,
    force: false,
  });
  return { appId: appPackage.appId, version: appPackage.version, commit: commit.sha };
}

module.exports = {
  GitHubPublishError,
  PackageValidationError,
  isAuthorizedAdmin,
  isValidAppId,
  publishPackage,
  validatePackagePayload,
};
