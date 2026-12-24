"use client";

import * as React from "react";
import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

/** A field to draw in, with the mouse, a pen or a finger. */
export function DrawingField({
  id,
  label,
  isEmpty,
  onStroke,
  onClear,
  disabled,
}: {
  id: string;
  label: string;
  isEmpty: boolean;
  /** One line, as fractions of the width and height, and the whole drawing as a PNG. */
  onStroke: (points: [number, number][], image: () => string) => void;
  onClear: () => void;
  disabled?: boolean;
}) {
  const canvasRef = React.useRef<HTMLCanvasElement>(null);
  const stroke = React.useRef<[number, number][] | null>(null);

  /** Remember the point and return its place on the canvas. */
  const at = (event: React.PointerEvent<HTMLCanvasElement>): [number, number] => {
    const canvas = event.currentTarget;
    const rect = canvas.getBoundingClientRect();
    const within = (value: number) => Math.min(1, Math.max(0, value));
    const x = within((event.clientX - rect.left) / rect.width);
    const y = within((event.clientY - rect.top) / rect.height);
    stroke.current?.push([x, y]);
    return [x * canvas.width, y * canvas.height];
  };

  const start = (event: React.PointerEvent<HTMLCanvasElement>) => {
    const context = event.currentTarget.getContext("2d");
    if (!context || disabled) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    stroke.current = [];
    context.lineWidth = 5;
    context.lineCap = "round";
    context.lineJoin = "round";
    context.strokeStyle = "#1e293b";
    context.beginPath();
    context.moveTo(...at(event));
  };

  const draw = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (!stroke.current) return;
    const context = event.currentTarget.getContext("2d");
    context?.lineTo(...at(event));
    context?.stroke();
  };

  const stop = () => {
    const points = stroke.current;
    stroke.current = null;
    if (!points || points.length < 2) return;
    onStroke(points, () => canvasRef.current?.toDataURL("image/png") ?? "");
  };

  const clear = () => {
    const canvas = canvasRef.current;
    canvas?.getContext("2d")?.clearRect(0, 0, canvas.width, canvas.height);
    onClear();
  };

  return (
    <div className="space-y-2">
      <canvas
        id={id}
        ref={canvasRef}
        width={900}
        height={300}
        aria-label={label}
        onPointerDown={start}
        onPointerMove={draw}
        onPointerUp={stop}
        onPointerCancel={stop}
        className="w-full aspect-[3/1] rounded-lg border border-dashed border-zinc-300 dark:border-zinc-700 bg-white cursor-crosshair touch-none"
      />
      <Button type="button" variant="ghost" size="sm" onClick={clear} disabled={disabled || isEmpty} className="gap-1">
        <RotateCcw className="w-3.5 h-3.5" />
        Clear
      </Button>
    </div>
  );
}
