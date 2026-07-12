import { useEffect, useState } from "react";
import {
  createSkill,
  getMcpServers,
  getSkill,
  getSkills,
  getTools,
  removeMcpServer,
  saveMcpServer,
  setToolPermission,
  type McpServer,
  type SkillDetail,
  type SkillSummary,
  type ToolInfo,
} from "./api";
import { Offline } from "./HelmView";

// The Charts (§16.2 G, §13–14): skills hub (search/inspect/create),
// per-role tool permissions, and MCP server management.
type Tab = "skills" | "tools" | "mcp";

export function SkillsView() {
  const [tab, setTab] = useState<Tab>("skills");
  const [err, setErr] = useState("");

  if (err) return <Offline what="The Charts" />;

  return (
    <div className="view">
      <h2 className="view-title">The Charts</h2>
      <div className="skill-tabs">
        {(["skills", "tools", "mcp"] as Tab[]).map((t) => (
          <button
            key={t}
            className={t === tab ? "active" : ""}
            onClick={() => setTab(t)}
          >
            {t === "skills" ? "Skills" : t === "tools" ? "Tool Permissions" : "MCP Servers"}
          </button>
        ))}
      </div>

      {tab === "skills" && <SkillsHub onError={setErr} />}
      {tab === "tools" && <ToolPermissions onError={setErr} />}
      {tab === "mcp" && <McpServers onError={setErr} />}
    </div>
  );
}

// -- Skills hub ------------------------------------------------------------

function SkillsHub({ onError }: { onError: (e: string) => void }) {
  const [skills, setSkills] = useState<SkillSummary[]>([]);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<SkillDetail | null>(null);
  const [creating, setCreating] = useState(false);

  function reload(q?: string) {
    getSkills(q)
      .then(setSkills)
      .catch((e) => onError(String(e)));
  }
  useEffect(() => reload(), []);

  function open(name: string) {
    getSkill(name)
      .then(setSelected)
      .catch((e) => onError(String(e)));
  }

  return (
    <>
      <div className="view-section">
        <div className="skill-toolbar">
          <input
            className="skill-search"
            placeholder="Search skills…"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              reload(e.target.value || undefined);
            }}
          />
          <button className="skill-new" onClick={() => setCreating(true)}>
            + New skill
          </button>
        </div>

        <div className="skill-list">
          {skills.map((s) => (
            <button key={s.name} className="skill-card" onClick={() => open(s.name)}>
              <div className="skill-card-head">
                <span className="mono">{s.name}</span>
                <span className={`skill-source src-${s.source}`}>{s.source}</span>
              </div>
              <div className="muted">{s.description || "No description."}</div>
              <div className="tag-row">
                {s.roles.map((r) => (
                  <span key={r} className="tag role-tag">{r}</span>
                ))}
                {s.tags.map((t) => (
                  <span key={t} className="tag">{t}</span>
                ))}
              </div>
            </button>
          ))}
          {skills.length === 0 && <div className="muted">No skills found.</div>}
        </div>
      </div>

      {selected && (
        <SkillDetailModal skill={selected} onClose={() => setSelected(null)} />
      )}
      {creating && (
        <NewSkillModal
          onClose={() => setCreating(false)}
          onCreated={() => {
            setCreating(false);
            reload(query || undefined);
          }}
          onError={onError}
        />
      )}
    </>
  );
}

function SkillDetailModal({
  skill,
  onClose,
}: {
  skill: SkillDetail;
  onClose: () => void;
}) {
  return (
    <div className="modal-scrim" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="detail-head">
          {skill.name}
          <span className={`skill-source src-${skill.source}`}>{skill.source}</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        <div
          className={skill.vetting.is_safe ? "vet-ok" : "vet-warn"}
        >
          {skill.vetting.is_safe
            ? "✅ Passed security vetting"
            : `⚠ ${skill.vetting.warnings.length} vetting warning(s)`}
          {skill.vetting.warnings.map((w) => (
            <div key={w} className="vet-line">{w}</div>
          ))}
        </div>
        <pre className="skill-body">{skill.body}</pre>
      </div>
    </div>
  );
}

function NewSkillModal({
  onClose,
  onCreated,
  onError,
}: {
  onClose: () => void;
  onCreated: () => void;
  onError: (e: string) => void;
}) {
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [tags, setTags] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  async function submit() {
    setBusy(true);
    setMsg("");
    try {
      const res = await createSkill({
        skill_name: name.trim(),
        description: desc,
        body,
        roles: [],
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      if (!res.ok) {
        setMsg(res.error || "Could not create skill.");
      } else if (res.vetting && !res.vetting.is_safe) {
        setMsg(`Created, but flagged: ${res.vetting.warnings.join("; ")}`);
        onCreated();
      } else {
        onCreated();
      }
    } catch (e) {
      onError(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-scrim" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="detail-head">
          New skill
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        <label className="skill-field">
          <span>Name (slug)</span>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="jwt-auth-patterns" />
        </label>
        <label className="skill-field">
          <span>Description</span>
          <input value={desc} onChange={(e) => setDesc(e.target.value)} />
        </label>
        <label className="skill-field">
          <span>Tags (comma-separated)</span>
          <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="python, auth" />
        </label>
        <label className="skill-field">
          <span>Body (markdown)</span>
          <textarea rows={8} value={body} onChange={(e) => setBody(e.target.value)} />
        </label>
        {msg && <div className="vet-warn">{msg}</div>}
        <div className="modal-actions">
          <button className="skill-new" disabled={busy || !name.trim() || !body.trim()} onClick={submit}>
            {busy ? "Saving…" : "Save skill"}
          </button>
        </div>
      </div>
    </div>
  );
}

// -- Tool permissions ------------------------------------------------------

function ToolPermissions({ onError }: { onError: (e: string) => void }) {
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [roles, setRoles] = useState<string[]>([]);
  const [saved, setSaved] = useState("");

  useEffect(() => {
    getTools()
      .then((r) => {
        setTools(r.tools);
        setRoles(r.roles);
      })
      .catch((e) => onError(String(e)));
  }, []);

  async function toggle(tool: ToolInfo, role: string) {
    const has = tool.allowed_roles.includes(role);
    const next = has
      ? tool.allowed_roles.filter((r) => r !== role)
      : [...tool.allowed_roles, role];
    const res = await setToolPermission(tool.name, next);
    if (res.ok) {
      setTools((prev) =>
        prev.map((t) =>
          t.name === tool.name ? { ...t, allowed_roles: res.allowed_roles ?? next } : t
        )
      );
      setSaved(tool.name);
      setTimeout(() => setSaved(""), 1200);
    }
  }

  return (
    <div className="view-section">
      <div className="detail-head">
        Tool permissions
        <span className="muted"> — no roles selected means all crew may use it</span>
      </div>
      {tools.map((t) => (
        <div key={t.name} className="tool-row">
          <div className="tool-head">
            <span className="mono">{t.name}</span>
            <span className={`tool-cat cat-${t.category}`}>{t.category}</span>
            {saved === t.name && <span className="saved-flash">saved ✓</span>}
          </div>
          <div className="muted tool-desc">{t.description}</div>
          <div className="tag-row">
            {roles.map((role) => {
              const on = t.allowed_roles.includes(role);
              return (
                <button
                  key={role}
                  className={`role-chip ${on ? "on" : ""}`}
                  onClick={() => toggle(t, role)}
                >
                  {role}
                </button>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

// -- MCP servers -----------------------------------------------------------

function McpServers({ onError }: { onError: (e: string) => void }) {
  const [servers, setServers] = useState<McpServer[]>([]);
  const [name, setName] = useState("");
  const [command, setCommand] = useState("");
  const [argsText, setArgsText] = useState("");
  const [msg, setMsg] = useState("");

  function reload() {
    getMcpServers()
      .then(setServers)
      .catch((e) => onError(String(e)));
  }
  useEffect(() => reload(), []);

  async function add() {
    setMsg("");
    const res = await saveMcpServer({
      name: name.trim(),
      command: command.trim(),
      args: argsText.split(" ").map((a) => a.trim()).filter(Boolean),
      transport: "stdio",
    });
    if (!res.ok) {
      setMsg(res.error || "Could not save server.");
      return;
    }
    setName("");
    setCommand("");
    setArgsText("");
    reload();
  }

  async function remove(n: string) {
    await removeMcpServer(n);
    reload();
  }

  return (
    <div className="view-section">
      <div className="detail-head">MCP servers</div>
      {servers.map((s) => (
        <div key={s.name} className="provider-row">
          <span className="mono">{s.name}</span>
          <span className="muted">
            {s.transport === "stdio"
              ? `${s.command} ${s.args.join(" ")}`.trim()
              : s.url}
          </span>
          <span className={s.enabled ? "key-set" : "key-missing"}>
            {s.enabled ? "enabled" : "disabled"}
          </span>
          <button className="modal-close" onClick={() => remove(s.name)}>✕</button>
        </div>
      ))}
      {servers.length === 0 && <div className="muted">No MCP servers configured.</div>}

      <div className="mcp-add">
        <input placeholder="name (e.g. filesystem)" value={name} onChange={(e) => setName(e.target.value)} />
        <input placeholder="command (e.g. npx)" value={command} onChange={(e) => setCommand(e.target.value)} />
        <input placeholder="args (space-separated)" value={argsText} onChange={(e) => setArgsText(e.target.value)} />
        <button className="skill-new" disabled={!name.trim()} onClick={add}>
          + Add server
        </button>
      </div>
      {msg && <div className="vet-warn">{msg}</div>}
    </div>
  );
}
