import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { FileUp, FolderKanban, Image, Paperclip } from "lucide-react";
import { api } from "../api/index.js";
import { useUser } from "../context/index.js";
import { log } from "./log.js";

export const FILE_ACCEPT = ".pdf,.docx,.pptx,.xlsx,.xlsm,.csv,.txt,.md,.html,.htm,.png,.jpg,.jpeg,.tif,.tiff,.bmp";
export const IMAGE_ACCEPT = ".png,.jpg,.jpeg,.tif,.tiff,.bmp";
export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;
export const MAX_UPLOAD_FILES = 8;

export const COMPOSER_PLUS_OPTIONS = [
  { id: "attach", label: "Attach files", hint: "PDF, Word, Excel, or text", icon: Paperclip },
  { id: "upload", label: "Upload documents", hint: "Summarize and analyze", icon: FileUp },
  { id: "project", label: "Link project", hint: "Use an existing project", icon: FolderKanban },
  { id: "image", label: "Add image", hint: "Photo or screenshot", icon: Image },
];

export const MODEL_STORAGE_KEY = "nexus.chat.model_alias";
export const DEFAULT_MODEL_ALIAS = "haiku";

export function readStoredModelAlias() {
  try {
    return localStorage.getItem(MODEL_STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

export function writeStoredModelAlias(alias) {
  try {
    localStorage.setItem(MODEL_STORAGE_KEY, alias);
  } catch {
    /* ignore quota / private-mode failures */
  }
}

export function messageAttachments(message) {
  if (Array.isArray(message?.attachments) && message.attachments.length) {
    return message.attachments;
  }
  if (message?.attachment?.name) {
    return [message.attachment];
  }
  return [];
}

export function defaultFileAsk(files) {
  if (!files?.length) return "";
  if (files.length === 1) return `Summarize and analyze ${files[0].name}`;
  return `Summarize and analyze these ${files.length} files`;
}

export function fileIdentity(file) {
  return `${file.name}:${file.size}:${file.lastModified}`;
}

export function appendComposerFiles(current, fileList) {
  const next = [...(current || [])];
  const seen = new Set(next.map((item) => fileIdentity(item.file)));
  const errors = [];
  for (const file of Array.from(fileList || [])) {
    if (next.length >= MAX_UPLOAD_FILES) {
      errors.push(`You can attach up to ${MAX_UPLOAD_FILES} files.`);
      break;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      errors.push(`${file.name} is larger than 25 MB.`);
      continue;
    }
    const key = fileIdentity(file);
    if (seen.has(key)) continue;
    seen.add(key);
    next.push({ file, href: URL.createObjectURL(file) });
  }
  return { attachments: next, errors };
}

export function revokeComposerFiles(items) {
  for (const item of items || []) {
    if (item?.href?.startsWith("blob:")) URL.revokeObjectURL(item.href);
  }
}

export async function streamChatTurn({
  moduleId,
  projectId,
  flow,
  message,
  conversationId,
  modelAlias,
  file,
  files,
  signal,
  onStart,
  onStatus,
  onToken,
  onDone,
}) {
  const uploads = files || (file ? [file] : []);
  await api.streamChat(
    moduleId,
    { message, conversationId, modelAlias, projectId, flow, files: uploads },
    {
      onStart,
      onStatus,
      onToken: (token) => {
        try {
          flushSync(() => onToken(token));
        } catch {
          onToken(token);
        }
      },
      onDone,
    },
    signal,
  );
}

export function useChatModels() {
  const { user, status, updatePreferences } = useUser();
  const preferred = user?.preferredModel || DEFAULT_MODEL_ALIAS;
  const [chatModels, setChatModels] = useState([]);
  const [defaultAlias, setDefaultAlias] = useState(DEFAULT_MODEL_ALIAS);
  const [modelAlias, setModelAlias] = useState(() => readStoredModelAlias() || preferred || DEFAULT_MODEL_ALIAS);

  useEffect(() => {
    if (status === "success" && preferred) {
      setModelAlias(preferred);
      writeStoredModelAlias(preferred);
    }
  }, [status, preferred]);

  useEffect(() => {
    api.models()
      .then((catalog) => {
        const models = catalog.models || [];
        const fallback = preferred || catalog.default || DEFAULT_MODEL_ALIAS;
        setChatModels(models);
        setDefaultAlias(preferred || catalog.default || DEFAULT_MODEL_ALIAS);
        const known = new Set(models.map((m) => m.id));
        known.add(fallback);
        known.add("haiku");
        known.add("fast");
        models.forEach((m) => (m.aliases || []).forEach((alias) => known.add(alias)));
        const stored = preferred || readStoredModelAlias();
        if (!stored || !known.has(stored)) {
          setModelAlias(fallback);
          writeStoredModelAlias(fallback);
        } else {
          setModelAlias(stored);
          writeStoredModelAlias(stored);
        }
      })
      .catch(() => {});
  }, [preferred]);

  const selectedModel = chatModels.find((m) => m.id === modelAlias)
    || chatModels.find((m) => (m.aliases || []).includes(modelAlias));
  const selectedModelLabel = modelAlias === defaultAlias
    ? "Default"
    : (selectedModel?.label || modelAlias);
  const selectedModelTitle = selectedModel?.label || selectedModelLabel;
  const modelMenuItems = [
    { id: defaultAlias, label: "Default", hint: "Recommended set of models" },
    ...chatModels.map((m) => ({ id: m.id, label: m.label, hint: "" })),
  ];

  function selectModel(id) {
    setModelAlias(id);
    writeStoredModelAlias(id);
    if (status === "success") {
      updatePreferences({ preferred_model: id }).catch((err) => log.error("model_preference_failed", err));
    }
  }

  return {
    modelAlias,
    selectedModelLabel,
    selectedModelTitle,
    modelMenuItems,
    selectModel,
  };
}
