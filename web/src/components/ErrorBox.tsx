import type { ReactNode } from "react";
import { Icon } from "./Icon";

export function ErrorBox({ title, body, actions }: { title: string; body: string; actions?: ReactNode }) {
  return (
    <div className="err" role="alert">
      <Icon name="alert" className="ic" />
      <div>
        <b>{title}</b>
        <span>{body}</span>
        {actions && <div className="acts">{actions}</div>}
      </div>
    </div>
  );
}
