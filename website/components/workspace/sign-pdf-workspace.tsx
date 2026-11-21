"use client";

import * as React from "react";
import {
  PenTool,
  ShieldCheck,
  ShieldAlert,
  FileCheck2,
  KeyRound,
  Sparkles,
  AlertTriangle,
  RotateCcw,
  CheckCircle2,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import {
  SignatureVerificationResponse,
  VisualSignature,
} from "@/lib/schemas/security";

export interface SignPdfWorkspaceProps {
  fileId: string;
  filename: string;
  pageCount?: number;
  onSigningComplete?: (outputFileId: string, downloadUrl: string) => void;
  disabled?: boolean;
}

export function SignPdfWorkspace({
  fileId,
  filename,
  pageCount = 1,
  onSigningComplete,
  disabled = false,
}: SignPdfWorkspaceProps) {
  // Mode: "visual" or "digital"
  const [signingMode, setSigningMode] = React.useState<"visual" | "digital">("visual");

  // Visual signature options
  const [visualType, setVisualType] = React.useState<"drawn" | "typed" | "image">("typed");
  const [signerName, setSignerName] = React.useState("Authorized Signer");
  const [pageNumber, setPageNumber] = React.useState(1);
  const [posX, setPosX] = React.useState(72.0);
  const [posY, setPosY] = React.useState(100.0);
  const [sigWidth, setSigWidth] = React.useState(180.0);
  const [sigHeight, setSigHeight] = React.useState(60.0);
  const [imageB64, setImageB64] = React.useState<string | null>(null);

  // Digital signature credentials
  const [reason, setReason] = React.useState("Document approval and authenticity");
  const [location, setLocation] = React.useState("Startup-PDF Privacy Engine");
  const [certPem, setCertPem] = React.useState("");
  const [keyPem, setKeyPem] = React.useState("");
  const [isGeneratingCert, setIsGeneratingCert] = React.useState(false);
  const [certGeneratedNote, setCertGeneratedNote] = React.useState<string | null>(null);

  // Signing execution state
  const [isSigning, setIsSigning] = React.useState(false);
  const [signingError, setSigningError] = React.useState<string | null>(null);
  const [successInfo, setSuccessInfo] = React.useState<{ outputFileId: string; downloadUrl: string } | null>(null);

  // Signature verification state
  const [isVerifying, setIsVerifying] = React.useState(false);
  const [verificationResult, setVerificationResult] = React.useState<SignatureVerificationResponse | null>(null);

  // Simple Canvas drawing reference
  const canvasRef = React.useRef<HTMLCanvasElement | null>(null);
  const [isDrawing, setIsDrawing] = React.useState(false);

  // Handle Canvas Drawing
  const startDrawing = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    setIsDrawing(true);
    const rect = canvas.getBoundingClientRect();
    ctx.lineWidth = 2.5;
    ctx.lineCap = "round";
    ctx.strokeStyle = "#1e293b";
    ctx.beginPath();
    ctx.moveTo(e.clientX - rect.left, e.clientY - rect.top);
  };

  const draw = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const rect = canvas.getBoundingClientRect();
    ctx.lineTo(e.clientX - rect.left, e.clientY - rect.top);
    ctx.stroke();
  };

  const stopDrawing = () => {
    if (!isDrawing) return;
    setIsDrawing(false);
    const canvas = canvasRef.current;
    if (canvas) {
      setImageB64(canvas.toDataURL("image/png"));
    }
  };

  const clearCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    setImageB64(null);
  };

  // Image Upload handler
  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (event) => {
      setImageB64(event.target?.result as string);
    };
    reader.readAsDataURL(file);
  };

  // Generate ephemeral test certificate
  const handleGenerateCert = async () => {
    try {
      setIsGeneratingCert(true);
      const res = await apiClient.generateSelfSignedCert(signerName);
      setCertPem(res.certPem);
      setKeyPem(res.keyPem);
      setCertGeneratedNote("Generated 2048-bit RSA in-memory evaluation certificate.");
    } catch (err) {
      setSigningError(err instanceof Error ? err.message : "Failed to generate certificate.");
    } finally {
      setIsGeneratingCert(false);
    }
  };

  // Verify Signatures
  const handleVerifySignatures = async () => {
    try {
      setIsVerifying(true);
      const res = await apiClient.verifySignatures(fileId);
      setVerificationResult(res);
    } catch (err) {
      setSigningError(err instanceof Error ? err.message : "Failed to verify document signatures.");
    } finally {
      setIsVerifying(false);
    }
  };

  // Execute Signing
  const handleSignDocument = async () => {
    try {
      setIsSigning(true);
      setSigningError(null);

      const visualOpts: VisualSignature = {
        pageNumber,
        x: posX,
        y: posY,
        width: sigWidth,
        height: sigHeight,
        signatureType: visualType,
        signerName,
        imageBase64: imageB64,
      };

      const res = await apiClient.signDocument({
        fileId,
        signerName,
        reason,
        location,
        certPem: signingMode === "digital" && certPem ? certPem : undefined,
        keyPem: signingMode === "digital" && keyPem ? keyPem : undefined,
        visualSignature: visualOpts,
      });

      setSuccessInfo({
        outputFileId: res.outputFileId,
        downloadUrl: res.downloadUrl,
      });

      if (onSigningComplete) {
        onSigningComplete(res.outputFileId, res.downloadUrl);
      }
    } catch (err) {
      setSigningError(err instanceof Error ? err.message : "Signature generation failed.");
    } finally {
      setIsSigning(false);
    }
  };

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400">
            <PenTool className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
              Sign PDF Document
            </h3>
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              {filename} ({pageCount} page{pageCount > 1 ? "s" : ""})
            </p>
          </div>
        </div>

        {/* Existing Signature Verification Button */}
        <Button
          variant="outline"
          size="sm"
          onClick={handleVerifySignatures}
          disabled={disabled || isVerifying}
          className="text-xs gap-1.5"
        >
          <FileCheck2 className="w-3.5 h-3.5" />
          {isVerifying ? "Verifying..." : "Verify Existing Signatures"}
        </Button>
      </div>

      {/* Signature Verification Banner if Run */}
      {verificationResult && (
        <div
          className={`p-4 rounded-xl border ${
            verificationResult.hasTamperedSignatures
              ? "bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-900/60 text-rose-900 dark:text-rose-200"
              : verificationResult.totalSignatures > 0
              ? "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-900/60 text-emerald-900 dark:text-emerald-200"
              : "bg-zinc-50 dark:bg-zinc-800/40 border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300"
          }`}
        >
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2 font-medium text-xs">
              {verificationResult.hasTamperedSignatures ? (
                <ShieldAlert className="w-4 h-4 text-rose-600 dark:text-rose-400" />
              ) : verificationResult.totalSignatures > 0 ? (
                <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              ) : (
                <PenTool className="w-4 h-4 text-zinc-500" />
              )}
              <span>
                {verificationResult.totalSignatures === 0
                  ? "No cryptographic digital signatures detected in this document."
                  : `${verificationResult.totalSignatures} Digital Signature(s) Discovered`}
              </span>
            </div>
            {verificationResult.totalSignatures > 0 && (
              <span
                className={`text-[11px] px-2 py-0.5 rounded-full font-semibold ${
                  verificationResult.hasTamperedSignatures
                    ? "bg-rose-200 dark:bg-rose-900 text-rose-800 dark:text-rose-200"
                    : "bg-emerald-200 dark:bg-emerald-900 text-emerald-800 dark:text-emerald-200"
                }`}
              >
                {verificationResult.hasTamperedSignatures ? "Tampered / Corrupted" : "All Signatures Valid"}
              </span>
            )}
          </div>

          {verificationResult.signatures.map((sig) => (
            <div
              key={sig.signatureId}
              className="mt-2 text-xs p-3 rounded-lg bg-white/70 dark:bg-zinc-900/70 border border-zinc-200/60 dark:border-zinc-800/60 space-y-1"
            >
              <div className="flex justify-between font-medium">
                <span>Signer: {sig.signerName}</span>
                <span className={sig.isValid ? "text-emerald-600" : "text-rose-600"}>
                  {sig.isValid ? "Digest Verified" : "Digest Mismatch"}
                </span>
              </div>
              {sig.signingTime && <p className="text-zinc-500">Time: {sig.signingTime}</p>}
              {sig.certSubject && <p className="text-zinc-500 truncate">Certificate: {sig.certSubject}</p>}
              <p className="text-[10px] text-zinc-400 font-mono">
                ByteRange: [{sig.byteRange.join(", ")}]
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Mode Selector */}
      <div className="space-y-2">
        <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">
          Signature Type
        </label>
        <div className="grid grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => setSigningMode("visual")}
            className={`p-3 rounded-xl border text-left transition-all ${
              signingMode === "visual"
                ? "border-emerald-600 bg-emerald-50/40 dark:bg-emerald-950/30 text-emerald-950 dark:text-emerald-200"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300 text-zinc-700 dark:text-zinc-300"
            }`}
          >
            <div className="flex items-center gap-2 font-semibold text-xs mb-1">
              <PenTool className="w-4 h-4 text-emerald-600" />
              Visual Electronic Stamp
            </div>
            <p className="text-[11px] text-zinc-500 dark:text-zinc-400 leading-snug">
              Place a handwritten signature, typed script, or signature image onto any page.
            </p>
          </button>

          <button
            type="button"
            onClick={() => setSigningMode("digital")}
            className={`p-3 rounded-xl border text-left transition-all ${
              signingMode === "digital"
                ? "border-emerald-600 bg-emerald-50/40 dark:bg-emerald-950/30 text-emerald-950 dark:text-emerald-200"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300 text-zinc-700 dark:text-zinc-300"
            }`}
          >
            <div className="flex items-center gap-2 font-semibold text-xs mb-1">
              <KeyRound className="w-4 h-4 text-emerald-600" />
              Cryptographic Digital Signature
            </div>
            <p className="text-[11px] text-zinc-500 dark:text-zinc-400 leading-snug">
              ISO 32000-1 detached PKCS#7 / CMS signing with X.509 certificate and digest verification.
            </p>
          </button>
        </div>
      </div>

      {/* Common Metadata Fields */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="space-y-1.5">
          <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Signer Name / Identity
          </label>
          <Input
            value={signerName}
            onChange={(e) => setSignerName(e.target.value)}
            placeholder="e.g. Jane Doe, VP Legal"
            disabled={disabled}
            className="text-xs h-9"
          />
        </div>

        <div className="space-y-1.5">
          <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Target Page
          </label>
          <Input
            type="number"
            min={1}
            max={pageCount}
            value={pageNumber}
            onChange={(e) => setPageNumber(Math.max(1, Math.min(pageCount, parseInt(e.target.value) || 1)))}
            disabled={disabled}
            className="text-xs h-9"
          />
        </div>
      </div>

      {/* Visual Signature Design Section */}
      <div className="space-y-3 p-4 rounded-xl border border-zinc-100 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30">
        <div className="flex items-center justify-between">
          <label className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">
            Visual Signature Style
          </label>
          <div className="flex gap-1.5">
            {(["typed", "drawn", "image"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setVisualType(t)}
                className={`text-xs px-2.5 py-1 rounded-md font-medium transition-colors ${
                  visualType === t
                    ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
                    : "bg-zinc-200/70 text-zinc-700 dark:bg-zinc-700 dark:text-zinc-300"
                }`}
              >
                {t.charAt(0).toUpperCase() + t.slice(1)}
              </button>
            ))}
          </div>
        </div>

        {/* Typed Preview */}
        {visualType === "typed" && (
          <div className="p-6 rounded-lg border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 flex items-center justify-center">
            <span className="font-serif italic text-2xl text-zinc-800 dark:text-zinc-200">
              {signerName || "Your Signature"}
            </span>
          </div>
        )}

        {/* Drawn Canvas */}
        {visualType === "drawn" && (
          <div className="space-y-2">
            <div className="border border-dashed border-zinc-300 dark:border-zinc-700 rounded-lg bg-white dark:bg-zinc-900 overflow-hidden relative">
              <canvas
                ref={canvasRef}
                width={400}
                height={120}
                onMouseDown={startDrawing}
                onMouseMove={draw}
                onMouseUp={stopDrawing}
                onMouseLeave={stopDrawing}
                className="w-full h-[120px] cursor-crosshair touch-none"
              />
            </div>
            <div className="flex justify-end">
              <Button
                variant="ghost"
                size="sm"
                onClick={clearCanvas}
                className="text-xs text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200 gap-1"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Clear Drawing
              </Button>
            </div>
          </div>
        )}

        {/* Image Upload */}
        {visualType === "image" && (
          <div className="space-y-2">
            <input
              type="file"
              accept="image/png, image/jpeg"
              onChange={handleImageUpload}
              className="text-xs file:mr-2 file:py-1 file:px-2.5 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-zinc-100 dark:file:bg-zinc-800 file:text-zinc-700 dark:file:text-zinc-300"
            />
            {imageB64 && (
              <div className="p-3 border rounded-lg bg-white dark:bg-zinc-900 max-h-24 flex items-center justify-center">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={imageB64} alt="Signature Preview" className="max-h-20 object-contain" />
              </div>
            )}
          </div>
        )}

        {/* Positioning Coordinates */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 text-xs">
          <div>
            <label className="text-zinc-500">X Position (pt)</label>
            <Input
              type="number"
              value={posX}
              onChange={(e) => setPosX(parseFloat(e.target.value) || 0)}
              className="h-8 text-xs mt-1"
            />
          </div>
          <div>
            <label className="text-zinc-500">Y Position (pt)</label>
            <Input
              type="number"
              value={posY}
              onChange={(e) => setPosY(parseFloat(e.target.value) || 0)}
              className="h-8 text-xs mt-1"
            />
          </div>
          <div>
            <label className="text-zinc-500">Width (pt)</label>
            <Input
              type="number"
              value={sigWidth}
              onChange={(e) => setSigWidth(parseFloat(e.target.value) || 160)}
              className="h-8 text-xs mt-1"
            />
          </div>
          <div>
            <label className="text-zinc-500">Height (pt)</label>
            <Input
              type="number"
              value={sigHeight}
              onChange={(e) => setSigHeight(parseFloat(e.target.value) || 60)}
              className="h-8 text-xs mt-1"
            />
          </div>
        </div>
      </div>

      {/* Digital Signature Credentials Section */}
      {signingMode === "digital" && (
        <div className="space-y-4 p-4 rounded-xl border border-zinc-100 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <KeyRound className="w-4 h-4 text-emerald-600" />
              <label className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">
                X.509 Cryptographic Credentials
              </label>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={handleGenerateCert}
              disabled={isGeneratingCert || disabled}
              className="text-xs gap-1.5"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-500" />
              {isGeneratingCert ? "Generating..." : "Generate Ephemeral Test Cert"}
            </Button>
          </div>

          {certGeneratedNote && (
            <div className="text-xs text-emerald-700 dark:text-emerald-400 flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5" />
              {certGeneratedNote}
            </div>
          )}

          <div className="space-y-2">
            <label className="text-xs font-medium text-zinc-600 dark:text-zinc-400">
              Certificate PEM (X.509)
            </label>
            <textarea
              rows={3}
              value={certPem}
              onChange={(e) => setCertPem(e.target.value)}
              placeholder="-----BEGIN CERTIFICATE----- ... ----END CERTIFICATE-----"
              className="w-full text-[11px] font-mono p-2.5 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-zinc-800 dark:text-zinc-200"
            />
          </div>

          <div className="space-y-2">
            <label className="text-xs font-medium text-zinc-600 dark:text-zinc-400">
              Private Key PEM (RSA)
            </label>
            <textarea
              rows={3}
              value={keyPem}
              onChange={(e) => setKeyPem(e.target.value)}
              placeholder="-----BEGIN RSA PRIVATE KEY----- ... -----END RSA PRIVATE KEY-----"
              className="w-full text-[11px] font-mono p-2.5 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-zinc-800 dark:text-zinc-200"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-zinc-500">Signing Reason</label>
              <Input
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="h-8 text-xs mt-1"
              />
            </div>
            <div>
              <label className="text-zinc-500">Signing Location</label>
              <Input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                className="h-8 text-xs mt-1"
              />
            </div>
          </div>
        </div>
      )}

      {/* Error Display */}
      {signingError && (
        <div className="flex items-start gap-2 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/60 text-xs text-rose-800 dark:text-rose-300">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-rose-600" />
          <span>{signingError}</span>
        </div>
      )}

      {/* Success Download Card */}
      {successInfo && (
        <div className="flex items-center justify-between p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/80">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
            <div>
              <p className="font-semibold text-xs text-emerald-950 dark:text-emerald-200">
                Document Signed Successfully
              </p>
              <p className="text-[11px] text-emerald-700/80 dark:text-emerald-300/80">
                Detached ISO 32000-1 signature applied with preserved incremental update.
              </p>
            </div>
          </div>
          <Button
            size="sm"
            onClick={() => apiClient.downloadJobOutput(successInfo.outputFileId)}
            className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs"
          >
            Download Signed PDF
          </Button>
        </div>
      )}

      {/* Action Button */}
      <div className="pt-2">
        <Button
          onClick={handleSignDocument}
          disabled={disabled || isSigning}
          className="w-full bg-emerald-600 hover:bg-emerald-700 text-white text-xs h-10 font-semibold gap-2"
        >
          <PenTool className="w-4 h-4" />
          {isSigning ? "Signing Document..." : "Sign and Export Document"}
        </Button>
      </div>
    </div>
  );
}
