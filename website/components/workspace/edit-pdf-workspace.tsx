"use client";

import * as React from "react";
import {
  Type,
  Square,
  Circle,
  Highlighter,
  Minus,
  PenTool,
  RotateCcw,
  RotateCw,
  Plus,
  Trash2,
  Layers,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { DrawingField } from "./drawing-field";

export interface EditOperation {
  id: string;
  type: "text" | "rectangle" | "circle" | "line" | "highlight" | "freehand";
  page: number;
  // Text fields
  text?: string;
  fontSize?: number;
  color?: string;
  alignment?: "left" | "center" | "right";
  // Geometry
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  x2?: number;
  y2?: number;
  points?: [number, number][];
  // Styling
  fillColor?: string;
  lineWidth?: number;
  opacity?: number;
}

export interface EditPdfWorkspaceProps {
  operations: EditOperation[];
  onChange: (ops: EditOperation[]) => void;
  disabled?: boolean;
}

export function EditPdfWorkspace({
  operations,
  onChange,
  disabled = false,
}: EditPdfWorkspaceProps) {
  const [activeTab, setActiveTab] = React.useState<"text" | "shapes" | "annotations">("text");
  const [selectedPage, setSelectedPage] = React.useState<number>(1);

  // Undo/Redo history stacks
  const [undoStack, setUndoStack] = React.useState<EditOperation[][]>([]);
  const [redoStack, setRedoStack] = React.useState<EditOperation[][]>([]);

  // Text inputs
  const [textValue, setTextValue] = React.useState("");
  const [fontSize, setFontSize] = React.useState(16);
  const [textColor, setTextColor] = React.useState("#000000");
  const [textX, setTextX] = React.useState(72);
  const [textY, setTextY] = React.useState(72);

  // Shape inputs
  const [shapeType, setShapeType] = React.useState<"rectangle" | "circle" | "line">("rectangle");
  const [shapeX, setShapeX] = React.useState(72);
  const [shapeY, setShapeY] = React.useState(150);
  const [shapeW, setShapeW] = React.useState(200);
  const [shapeH, setShapeH] = React.useState(100);
  const [strokeColor, setStrokeColor] = React.useState("#2563eb");
  const [fillColor, setFillColor] = React.useState("transparent");
  const [lineWidth, setLineWidth] = React.useState(2);

  // Annotation inputs
  const [annotType, setAnnotType] = React.useState<"highlight" | "freehand">("highlight");
  const [annotX, setAnnotX] = React.useState(72);
  const [annotY, setAnnotY] = React.useState(100);
  const [annotW, setAnnotW] = React.useState(250);
  const [annotH, setAnnotH] = React.useState(20);
  const [annotColor, setAnnotColor] = React.useState("#ffff00");
  // Lines drawn by hand, as fractions of the drawing field
  const [strokes, setStrokes] = React.useState<[number, number][][]>([]);
  const [drawingKey, setDrawingKey] = React.useState(0);

  const clearDrawing = () => {
    setStrokes([]);
    setDrawingKey((key) => key + 1);
  };

  const pushState = (newOps: EditOperation[]) => {
    setUndoStack((prev) => [...prev, operations]);
    setRedoStack([]);
    onChange(newOps);
  };

  const handleUndo = () => {
    if (undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    setRedoStack((r) => [...r, operations]);
    setUndoStack((u) => u.slice(0, -1));
    onChange(prev);
  };

  const handleRedo = () => {
    if (redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setUndoStack((u) => [...u, operations]);
    setRedoStack((r) => r.slice(0, -1));
    onChange(next);
  };

  const addTextOverlay = () => {
    if (!textValue.trim()) return;
    const op: EditOperation = {
      id: `text-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      type: "text",
      page: selectedPage,
      text: textValue,
      fontSize,
      color: textColor,
      x: textX,
      y: textY,
      alignment: "left",
    };
    pushState([...operations, op]);
  };

  const addShapeOverlay = () => {
    const op: EditOperation = {
      id: `shape-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      type: shapeType,
      page: selectedPage,
      x: shapeX,
      y: shapeY,
      width: shapeW,
      height: shapeH,
      color: strokeColor,
      fillColor: fillColor === "transparent" ? undefined : fillColor,
      lineWidth,
    };
    pushState([...operations, op]);
  };

  const addAnnotationOverlay = () => {
    const base = { page: selectedPage, color: annotColor };
    const newId = () => `annot-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    const added: EditOperation[] =
      annotType === "highlight"
        ? [{ ...base, id: newId(), type: "highlight", x: annotX, y: annotY, width: annotW, height: annotH, opacity: 0.35 }]
        : strokes.map((stroke) => ({
            ...base,
            id: newId(),
            type: "freehand",
            width: annotW,
            height: annotH,
            points: stroke.map(([x, y]) => [annotX + x * annotW, annotY + y * annotH]),
          }));
    pushState([...operations, ...added]);
    clearDrawing();
  };

  const removeOperation = (id: string) => {
    pushState(operations.filter((op) => op.id !== id));
  };

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-6">
      <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">2. Add your changes</h2>
      <p className="text-xs text-zinc-500">
        Positions are in points from the top left corner of the page. 72 points are one inch, and an A4 page is
        595 by 842 points.
      </p>

      {/* Page Selector & History Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-zinc-100 dark:border-zinc-800 pb-4">
        <div className="flex items-center gap-2">
          <Label htmlFor="page-select" className="text-xs font-semibold text-zinc-600 dark:text-zinc-400">
            Page:
          </Label>
          <Input
            id="page-select"
            type="number"
            min={1}
            value={selectedPage}
            onChange={(e) => setSelectedPage(Math.max(1, Math.floor(Number(e.target.value)) || 1))}
            disabled={disabled}
            className="h-8 w-20 text-xs"
          />
        </div>

        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleUndo}
            disabled={disabled || undoStack.length === 0}
            className="h-8 px-2.5 gap-1 text-xs"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Undo ({undoStack.length})
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleRedo}
            disabled={disabled || redoStack.length === 0}
            className="h-8 px-2.5 gap-1 text-xs"
          >
            <RotateCw className="w-3.5 h-3.5" />
            Redo ({redoStack.length})
          </Button>
        </div>
      </div>

      {/* Editing Tool Tabs */}
      <div className="space-y-4">
        <div className="flex border-b border-zinc-200 dark:border-zinc-800">
          <button
            type="button"
            onClick={() => setActiveTab("text")}
            className={`flex items-center gap-2 py-2 px-4 border-b-2 font-medium text-xs transition-colors ${
              activeTab === "text"
                ? "border-brand-600 text-brand-600 dark:text-brand-400"
                : "border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
            }`}
          >
            <Type className="w-4 h-4" />
            Text
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("shapes")}
            className={`flex items-center gap-2 py-2 px-4 border-b-2 font-medium text-xs transition-colors ${
              activeTab === "shapes"
                ? "border-brand-600 text-brand-600 dark:text-brand-400"
                : "border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
            }`}
          >
            <Square className="w-4 h-4" />
            Shapes
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("annotations")}
            className={`flex items-center gap-2 py-2 px-4 border-b-2 font-medium text-xs transition-colors ${
              activeTab === "annotations"
                ? "border-brand-600 text-brand-600 dark:text-brand-400"
                : "border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
            }`}
          >
            <Highlighter className="w-4 h-4" />
            Highlight and draw
          </button>
        </div>

        {/* Tab 1: Text Overlay */}
        {activeTab === "text" && (
          <div className="space-y-4 pt-2">
            <div className="space-y-1.5">
              <Label className="text-xs" htmlFor="edit-text">Text</Label>
              <Input
                id="edit-text"
                value={textValue}
                onChange={(e) => setTextValue(e.target.value)}
                placeholder="Text to add"
                disabled={disabled}
              />
            </div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Font Size (pt)</Label>
                <Input
                  type="number"
                  min={8}
                  max={96}
                  value={fontSize}
                  onChange={(e) => setFontSize(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Text Color</Label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={textColor}
                    onChange={(e) => setTextColor(e.target.value)}
                    disabled={disabled}
                    className="w-8 h-8 rounded border border-zinc-300 dark:border-zinc-700 cursor-pointer p-0.5"
                  />
                  <span className="text-xs text-zinc-600 dark:text-zinc-400 font-mono">{textColor}</span>
                </div>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">From the left</Label>
                <Input
                  type="number"
                  value={textX}
                  onChange={(e) => setTextX(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">From the top</Label>
                <Input
                  type="number"
                  value={textY}
                  onChange={(e) => setTextY(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
            </div>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={addTextOverlay}
              disabled={disabled || !textValue.trim()}
              className="gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" />
              Add text to page {selectedPage}
            </Button>
          </div>
        )}

        {/* Tab 2: Shapes */}
        {activeTab === "shapes" && (
          <div className="space-y-4 pt-2">
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setShapeType("rectangle")}
                className={`flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg border text-xs font-medium transition-colors ${
                  shapeType === "rectangle"
                    ? "border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-950/40 dark:text-brand-300"
                    : "border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300"
                }`}
              >
                <Square className="w-3.5 h-3.5" /> Rectangle
              </button>
              <button
                type="button"
                onClick={() => setShapeType("circle")}
                className={`flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg border text-xs font-medium transition-colors ${
                  shapeType === "circle"
                    ? "border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-950/40 dark:text-brand-300"
                    : "border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300"
                }`}
              >
                <Circle className="w-3.5 h-3.5" /> Circle
              </button>
              <button
                type="button"
                onClick={() => setShapeType("line")}
                className={`flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg border text-xs font-medium transition-colors ${
                  shapeType === "line"
                    ? "border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-950/40 dark:text-brand-300"
                    : "border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300"
                }`}
              >
                <Minus className="w-3.5 h-3.5" /> Line
              </button>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">From the left</Label>
                <Input
                  type="number"
                  value={shapeX}
                  onChange={(e) => setShapeX(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">From the top</Label>
                <Input
                  type="number"
                  value={shapeY}
                  onChange={(e) => setShapeY(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Width (pt)</Label>
                <Input
                  type="number"
                  value={shapeW}
                  onChange={(e) => setShapeW(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Height (pt)</Label>
                <Input
                  type="number"
                  value={shapeH}
                  onChange={(e) => setShapeH(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Stroke Color</Label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={strokeColor}
                    onChange={(e) => setStrokeColor(e.target.value)}
                    disabled={disabled}
                    className="w-8 h-8 rounded border border-zinc-300 dark:border-zinc-700 cursor-pointer p-0.5"
                  />
                  <span className="text-xs text-zinc-600 dark:text-zinc-400 font-mono">{strokeColor}</span>
                </div>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Fill Color</Label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={fillColor === "transparent" ? "#ffffff" : fillColor}
                    onChange={(e) => setFillColor(e.target.value)}
                    disabled={disabled}
                    className="w-8 h-8 rounded border border-zinc-300 dark:border-zinc-700 cursor-pointer p-0.5"
                  />
                  <button
                    type="button"
                    onClick={() => setFillColor("transparent")}
                    className="text-[11px] text-zinc-500 underline"
                  >
                    Clear Fill
                  </button>
                </div>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Stroke Width (pt)</Label>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={lineWidth}
                  onChange={(e) => setLineWidth(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
            </div>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={addShapeOverlay}
              disabled={disabled}
              className="gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" />
              Add shape to page {selectedPage}
            </Button>
          </div>
        )}

        {/* Tab 3: Annotations */}
        {activeTab === "annotations" && (
          <div className="space-y-4 pt-2">
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setAnnotType("highlight")}
                className={`flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg border text-xs font-medium transition-colors ${
                  annotType === "highlight"
                    ? "border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-950/40 dark:text-brand-300"
                    : "border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300"
                }`}
              >
                <Highlighter className="w-3.5 h-3.5" /> Highlight
              </button>
              <button
                type="button"
                onClick={() => {
                  setAnnotType("freehand");
                  setAnnotH((height) => Math.max(height, 80)); // The shape of the drawing field
                }}
                className={`flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg border text-xs font-medium transition-colors ${
                  annotType === "freehand"
                    ? "border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-950/40 dark:text-brand-300"
                    : "border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300"
                }`}
              >
                <PenTool className="w-3.5 h-3.5" /> Draw by hand
              </button>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">From the left</Label>
                <Input
                  type="number"
                  value={annotX}
                  onChange={(e) => setAnnotX(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">From the top</Label>
                <Input
                  type="number"
                  value={annotY}
                  onChange={(e) => setAnnotY(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Width (pt)</Label>
                <Input
                  type="number"
                  value={annotW}
                  onChange={(e) => setAnnotW(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Height (pt)</Label>
                <Input
                  type="number"
                  value={annotH}
                  onChange={(e) => setAnnotH(Number(e.target.value))}
                  disabled={disabled}
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Color</Label>
              <div className="flex items-center gap-3">
                {["#ffff00", "#a3e635", "#38bdf8", "#f472b6"].map((hex) => (
                  <button
                    key={hex}
                    type="button"
                    aria-label={`Color ${hex}`}
                    onClick={() => setAnnotColor(hex)}
                    style={{ backgroundColor: hex }}
                    className={`w-7 h-7 rounded-full border-2 transition-transform ${
                      annotColor === hex ? "scale-110 border-zinc-900 dark:border-zinc-100" : "border-transparent"
                    }`}
                  />
                ))}
              </div>
            </div>
            {annotType === "freehand" && (
              <div className="space-y-1">
                <Label htmlFor="edit-drawing" className="text-xs">
                  Draw here. The drawing is scaled to the width and height above.
                </Label>
                <DrawingField
                  key={drawingKey}
                  id="edit-drawing"
                  label="Draw here"
                  isEmpty={strokes.length === 0}
                  onStroke={(stroke) => setStrokes((all) => [...all, stroke])}
                  onClear={() => setStrokes([])}
                  disabled={disabled}
                />
              </div>
            )}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={addAnnotationOverlay}
              disabled={disabled || (annotType === "freehand" && strokes.length === 0)}
              className="gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" />
              Add to page {selectedPage}
            </Button>
          </div>
        )}
      </div>

      {/* Operation Queue & Layer List */}
      <div className="space-y-2 pt-2 border-t border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center justify-between">
          <Label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5" />
            Changes ({operations.length})
          </Label>
          {operations.length > 0 && (
            <button
              type="button"
              onClick={() => pushState([])}
              disabled={disabled}
              className="text-xs text-red-600 hover:text-red-700 dark:text-red-400 font-medium"
            >
              Clear All
            </button>
          )}
        </div>

        {operations.length === 0 ? (
          <p className="text-xs text-zinc-400 dark:text-zinc-500 italic py-2">
            No changes yet.
          </p>
        ) : (
          <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
            {operations.map((op, idx) => (
              <div
                key={op.id}
                className="flex items-center justify-between p-2 rounded-lg bg-zinc-50 dark:bg-zinc-800/60 border border-zinc-200/80 dark:border-zinc-750 text-xs"
              >
                <div className="flex items-center gap-2">
                  <span className="font-mono text-zinc-400 text-[10px]">#{idx + 1}</span>
                  <span className="font-medium text-zinc-800 dark:text-zinc-200 capitalize">
                    {op.type}:
                  </span>
                  <span className="text-zinc-600 dark:text-zinc-400 truncate max-w-[200px]">
                    {op.type === "text" ? `"${op.text}"` : `(${op.width}x${op.height}pt)`}
                  </span>
                  <span className="text-zinc-400 text-[11px]">Page {op.page}</span>
                </div>
                <button
                  type="button"
                  aria-label={`Remove change ${idx + 1}`}
                  onClick={() => removeOperation(op.id)}
                  disabled={disabled}
                  className="text-zinc-400 hover:text-red-600 transition-colors p-1"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
