import { FALLBACK_NOTICES } from "../constants";
import { useReviewState } from "../store";
import { noticeParts } from "../text";
import { Icon } from "./Icon";

export function Notices() {
  const { info } = useReviewState();
  return (
    <div className="notice" role="note" aria-label="How to read results">
      {(info?.notices ?? FALLBACK_NOTICES).map((n) => {
        const [lead, rest] = noticeParts(n);
        return (
          <span key={n}>
            <Icon name="info" className="ic" />
            <span><b>{lead}</b>{rest}</span>
          </span>
        );
      })}
    </div>
  );
}
