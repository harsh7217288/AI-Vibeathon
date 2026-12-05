import { CATALOG, CATEGORY_META } from "../../api/mocks/catalog";
import type { Category } from "../../types/contracts";

export function Palette() {
  const groups = Object.keys(CATEGORY_META) as Category[];
  return (
    <aside className="w-60 shrink-0 overflow-y-auto border-r border-line bg-surface p-3">
      <h2 className="mb-3 text-sm font-semibold text-sub">Nodes</h2>
      {groups.map((g) => (
        <section key={g} className="mb-4">
          <h3 className="mb-1 text-xs text-mute">{CATEGORY_META[g].label}</h3>
          {CATALOG.filter((n) => n.category === g).map((n) => (
            <div key={n.type} draggable
              onDragStart={(ev) => ev.dataTransfer.setData("application/nexus-node", n.type)}
              className="mb-1 cursor-grab rounded border border-line bg-raised px-2 py-1.5 text-sm hover:border-accent active:cursor-grabbing"
              style={{ borderLeft: `3px solid ${CATEGORY_META[g].color}` }}>
              {n.label}
            </div>
          ))}
        </section>
      ))}
    </aside>
  );
}
