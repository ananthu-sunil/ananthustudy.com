import { categories, type Mark, type Point } from "./model.ts";
export function paint(
  ctx: CanvasRenderingContext2D,
  marks: Mark[],
  w: number,
  h: number,
  selected?: string,
) {
  const scale = w / 600;
  for (const m of marks) {
    const points = m.points;
    const [a, b] = points[0],
      [c, d] = points.at(-1)!;
    const x = Math.min(a, c) * w,
      y = Math.min(b, d) * h,
      width = Math.abs(a - c) * w,
      height = Math.abs(b - d) * h;
    ctx.save();
    const color = m.kind === "Revision" ? categories[m.category] : m.color;
    ctx.strokeStyle = ctx.fillStyle = color;
    ctx.lineWidth = m.width * scale;
    ctx.lineCap = ctx.lineJoin = "round";
    ctx.beginPath();
    switch (m.kind) {
      case "Highlighter":
      case "Pen": {
        const high = m.kind === "Highlighter";
        if (high) ctx.globalAlpha = 0.32;
        ctx.lineWidth = m.width * scale * (high ? 6 : 1);
        ctx.moveTo(a * w, b * h);
        if (points.length === 1) ctx.lineTo(a * w + 0.1, b * h);
        for (const [u, v, p] of points.slice(1)) {
          ctx.lineTo(u * w, v * h);
          if (!high && p) {
            ctx.lineWidth = m.width * scale * (0.5 + p);
            ctx.stroke();
            ctx.beginPath();
            ctx.moveTo(u * w, v * h);
          }
        }
        ctx.stroke();
        break;
      }
      case "Ellipse":
        ctx.ellipse(
          x + width / 2,
          y + height / 2,
          width / 2,
          height / 2,
          0,
          0,
          Math.PI * 2,
        );
        ctx.stroke();
        break;
      case "Rectangle":
      case "Revision":
        if (m.kind === "Revision") {
          ctx.globalAlpha = 0.17;
          ctx.fillRect(x, y, width, height);
          ctx.globalAlpha = 1;
        }
        ctx.strokeRect(x, y, width, height);
        if (m.kind === "Revision") {
          ctx.translate(a * w, b * h);
          ctx.rotate((-m.angle * Math.PI) / 180);
          ctx.font = "bold " + 13 * scale + "px sans-serif";
          const title = m.category + (m.label ? " · " + m.label : "");
          ctx.fillRect(
            0,
            0,
            Math.min(250 * scale, ctx.measureText(title).width + 12 * scale),
            21 * scale,
          );
          ctx.fillStyle = m.category === "Important" ? "#17172c" : "white";
          ctx.fillText(title, 5 * scale, 15 * scale, 238 * scale);
        }
        break;
      case "Text":
      case "Note":
        ctx.translate(a * w, b * h);
        ctx.rotate((-m.angle * Math.PI) / 180);
        ctx.font = (14 + m.width) * scale + "px sans-serif";
        if (m.kind === "Note") {
          ctx.fillRect(0, 0, 22 * scale, 21 * scale);
          ctx.fillStyle = "white";
          ctx.fillText("N", 4 * scale, 16 * scale);
        } else ctx.fillText(m.label, 0, 16 * scale, w * 0.8);
        break;
      default:
        if (m.kind === "Highlight text") {
          ctx.globalAlpha = 0.35;
          ctx.fillRect(x, y, width, height);
        } else {
          const line = m.kind === "Strike" ? 0.5 : 1;
          if (m.angle % 180) {
            const xx = x + width * (m.angle === 90 ? line : 1 - line);
            ctx.moveTo(xx, y);
            ctx.lineTo(xx, y + height);
          } else {
            const yy = y + height * (m.angle === 180 ? 1 - line : line);
            ctx.moveTo(x, yy);
            ctx.lineTo(x + width, yy);
          }
          ctx.stroke();
        }
    }
    ctx.restore();
    if (selected === m.id) {
      ctx.save();
      ctx.strokeStyle = "#4747ef";
      ctx.setLineDash([5, 4]);
      ctx.strokeRect(x - 4, y - 4, width + 8, height + 8);
      ctx.restore();
    }
  }
}
export function hit(m: Mark, p: Point, w: number, h: number) {
  const [x, y] = p;
  return m.points.some(([a, b], i) => {
    const [c, d] = m.points[i + 1] ?? m.points[i];
    const pad = 10 + m.width;
    if (m.kind === "Text" || m.kind === "Note") {
      const dx = (x - a) * w,
        dy = (y - b) * h,
        angle = (m.angle * Math.PI) / 180;
      const u = dx * Math.cos(angle) - dy * Math.sin(angle),
        v = dx * Math.sin(angle) + dy * Math.cos(angle);
      return (
        u >= -pad &&
        v >= -pad &&
        v < 35 &&
        u < (m.kind === "Text" ? m.label.length * 11 + pad : 35)
      );
    }
    return (
      x >= Math.min(a, c) - pad / w &&
      x <= Math.max(a, c) + pad / w &&
      y >= Math.min(b, d) - pad / h &&
      y <= Math.max(b, d) + pad / h
    );
  });
}
