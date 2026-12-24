/**
 * JunoCommercial: the homepage film. Several real jobs, cut to music.
 *
 * Who: someone who just landed on junebug.ai and has never seen Juno.
 * Where: the "Watch Juno work" player on the homepage (16:9, sound on if they
 * press play) and the X feed (muted autoplay), so every beat reads silent.
 * One idea: you ask once, and Juno does the job on your Mac.
 * Beats: 120 BPM, one bar = 2 s = 60 frames. Bar 1 is the hook over the real
 * desktop (frame 0 is footage, never an empty frame). Each job then gets
 * `bars` bars and cuts on the bar line. The end card takes the last three bars
 * and the download line lands on the music's last hit.
 * Every pixel of footage is a screen recording of Juno from the demo rig. The
 * waits are sped up (segments), the camera punches in (camera); nothing is
 * drawn over the footage except the job's name and what was asked.
 * Accent: system blue on the word Juno. Flat macOS look, no glow.
 * Data: docs/juno-commercial.json. Rules: docs/MOTION-RULES.md.
 * Music: scripts/juno-commercial-music.py (synthesised here, no licence).
 */
import React from "react";
import {
	AbsoluteFill,
	Audio,
	Easing,
	Img,
	OffthreadVideo,
	Sequence,
	interpolate,
	staticFile,
	useCurrentFrame,
	useVideoConfig,
} from "remotion";
import film from "../../docs/juno-commercial.json";

const ink = {
	bg: "#0b0b0c",
	text: "#f5f5f7",
	mute: "#98989d",
	chip: "rgba(22,22,24,0.9)",
	accent: "#0a84ff",
	sans: "-apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Helvetica Neue', system-ui, sans-serif",
};
const easeOut = Easing.bezier(0.22, 1, 0.36, 1);
const easeIn = Easing.bezier(0.6, 0, 0.9, 0.35);
const easeInOut = Easing.bezier(0.65, 0, 0.35, 1);
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const FPS = 30;
export const BAR = 60; // frames in a bar at 120 BPM
const HOOK_BARS = 1;
const CARD_BARS = 3;

type Mask = [number, number, number, number, string]; // [x, y, w, h, colour] as fractions of the source frame; hides private text (a zip code) under a flat patch
type Segment = [number, number, number, Mask[]?]; // [fromSec, toSec, playbackRate, masks] in the source clip
type Camera = [number, number, number, number, number?]; // [clipSec, cx, cy, zoom, moveSec (0 = cut)]
type Job = {
	id: string;
	file: string; // under public/
	name: string; // one or two words, top left
	ask: string; // what was asked, shortened to fit a caption
	bars: number;
	segments: Segment[];
	camera: Camera[];
	aspect?: number; // source width / height, for placing masks under object-fit: cover (default 16:9)
};
const jobs = film.jobs as Job[];

export const commercialFrames = (HOOK_BARS + jobs.reduce((n, j) => n + j.bars, 0) + CARD_BARS) * BAR;

function clipTimeToOut(job: Job, t: number) {
	let out = 0;
	for (const [a, b, r] of job.segments) {
		if (t <= b) return out + Math.max(0, t - a) / r;
		out += (b - a) / r;
	}
	return out;
}
function cameraAt(job: Job, outSec: number) {
	const keys = job.camera.map(([t, cx, cy, z, move = 0.8]) => ({ at: clipTimeToOut(job, t), cx, cy, z, move }));
	let cur = keys[0];
	for (let i = 1; i < keys.length; i++) {
		const k = keys[i];
		if (outSec < k.at - 0.5 / FPS) break;
		const p = k.move > 0 ? interpolate(outSec, [k.at, k.at + k.move], [0, 1], { ...clamp, easing: easeInOut }) : 1;
		cur = { at: k.at, cx: cur.cx + (k.cx - cur.cx) * p, cy: cur.cy + (k.cy - cur.cy) * p, z: cur.z + (k.z - cur.z) * p, move: k.move };
	}
	return cur;
}

/** The footage for one job: its segments laid end to end, under one moving camera. */
const Footage: React.FC<{ job: Job; frames: number }> = ({ job, frames }) => {
	const frame = useCurrentFrame();
	const cam = cameraAt(job, frame / FPS);
	// Hold the last frame if the cut list runs short of the bar line.
	let at = 0;
	const parts = job.segments.map(([a, b, r], i) => {
		const len = Math.max(1, Math.round(((b - a) / r) * FPS));
		const from = at;
		at += len;
		const last = i === job.segments.length - 1;
		return { a, r, from, len: last ? Math.max(len, frames - from) : len, last, b, masks: job.segments[i][3] ?? [] };
	});
	// object-fit: cover trims a taller source top and bottom; masks are given in source fractions
	const keep = Math.min(1, (job.aspect ?? 16 / 9) / (16 / 9));
	const oy = (y: number) => (y - (1 - keep) / 2) / keep;
	return (
		<AbsoluteFill style={{ background: ink.bg, overflow: "hidden" }}>
			<AbsoluteFill
				style={{
					transform: `scale(${cam.z}) translate(${(0.5 - cam.cx) * 100}%, ${(0.5 - cam.cy) * 100}%)`,
					transformOrigin: "50% 50%",
				}}
			>
				{parts.map((p, i) => (
					<Sequence key={i} from={p.from} durationInFrames={p.len} layout="none">
						<OffthreadVideo
							src={staticFile(job.file)}
							trimBefore={Math.round(p.a * FPS)}
							trimAfter={p.last ? undefined : Math.round(p.b * FPS)}
							playbackRate={p.r}
							muted
							style={{ width: "100%", height: "100%", objectFit: "cover" }}
						/>
						{p.masks.map(([x, y, w, h, c], k) => (
							<div key={k} style={{ position: "absolute", left: `${x * 100}%`, top: `${oy(y) * 100}%`, width: `${w * 100}%`, height: `${(h / keep) * 100}%`, background: c }} />
						))}
					</Sequence>
				))}
			</AbsoluteFill>
		</AbsoluteFill>
	);
};

/** Job name top left, the ask in a chip at the bottom. Both land, hold, and leave before the result. */
const Labels: React.FC<{ job: Job; frames: number; index: number }> = ({ job, frames, index }) => {
	const frame = useCurrentFrame();
	const { width, height } = useVideoConfig();
	const u = Math.min(width, height) / 1080;
	const inP = interpolate(frame, [2, 16], [0, 1], { ...clamp, easing: easeOut });
	const askOut = interpolate(frame, [frames * 0.55, frames * 0.55 + 10], [1, 0], { ...clamp, easing: easeIn });
	return (
		<AbsoluteFill style={{ pointerEvents: "none" }}>
			<div
				style={{
					position: "absolute",
					left: 64 * u,
					top: 56 * u,
					display: "flex",
					alignItems: "center",
					gap: 16 * u,
					padding: `${14 * u}px ${26 * u}px`,
					borderRadius: 18 * u,
					background: ink.chip,
					opacity: inP,
					transform: `translateY(${(1 - inP) * -14 * u}px)`,
				}}
			>
				<span style={{ fontFamily: ink.sans, fontWeight: 600, fontSize: 26 * u, color: ink.mute, fontVariantNumeric: "tabular-nums" }}>
					{index + 1}/{jobs.length}
				</span>
				<span style={{ fontFamily: ink.sans, fontWeight: 600, fontSize: 40 * u, letterSpacing: -0.6 * u, color: ink.text }}>{job.name}</span>
			</div>
			<div style={{ position: "absolute", left: 0, right: 0, bottom: 64 * u, display: "flex", justifyContent: "center" }}>
				<div
					style={{
						maxWidth: width - 240 * u,
						padding: `${20 * u}px ${34 * u}px`,
						borderRadius: 22 * u,
						background: ink.chip,
						fontFamily: ink.sans,
						fontWeight: 500,
						fontSize: 34 * u,
						lineHeight: 1.25,
						letterSpacing: -0.3 * u,
						color: ink.text,
						textAlign: "center",
						opacity: inP * askOut,
						transform: `translateY(${(1 - inP) * 18 * u + (1 - askOut) * 10 * u}px)`,
					}}
				>
					“{job.ask}”
				</div>
			</div>
		</AbsoluteFill>
	);
};

const Words: React.FC<{ lines: string[]; size: number; start: number; exitAt?: number }> = ({ lines, size, start, exitAt }) => {
	const frame = useCurrentFrame();
	let i = 0;
	const exit = exitAt === undefined ? 1 : interpolate(frame, [exitAt, exitAt + 10], [1, 0], { ...clamp, easing: easeIn });
	return (
		<div style={{ opacity: exit }}>
			{lines.map((line, li) => (
				<div key={li} style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: `0 ${size * 0.26}px` }}>
					{line.split(" ").map((w, wi) => {
						const at = start + i++ * 0.09 * FPS;
						const p = interpolate(frame, [at, at + 0.7 * FPS], [0, 1], { ...clamp, easing: easeOut });
						return (
							<span
								key={wi}
								style={{
									display: "inline-block",
									opacity: p,
									transform: `translateY(${(1 - p) * 26}px)`,
									color: w.replace(/[^A-Za-z]/g, "") === "Juno" ? ink.accent : ink.text,
									fontFamily: ink.sans,
									fontWeight: 600,
									fontSize: size,
									letterSpacing: -size * 0.025,
									lineHeight: 1.08,
								}}
							>
								{w}
							</span>
						);
					})}
				</div>
			))}
		</div>
	);
};

export const JunoCommercial: React.FC = () => {
	const { width, height } = useVideoConfig();
	const frame = useCurrentFrame();
	const u = Math.min(width, height) / 1080;
	let at = HOOK_BARS * BAR;
	const cardFrom = commercialFrames - CARD_BARS * BAR;
	const cardP = interpolate(frame, [cardFrom, cardFrom + 12], [0, 1], { ...clamp, easing: easeOut });
	const lineAt = cardFrom + 2 * BAR; // the music's last hit
	const lineP = interpolate(frame, [lineAt - 2, lineAt + 14], [0, 1], { ...clamp, easing: easeOut });
	return (
		<AbsoluteFill style={{ background: ink.bg }}>
			<Audio src={staticFile(film.music)} volume={0.9} />
			{/* Bar 1: the real desktop with Juno's bar, held on its first frame, under the hook. */}
			<Sequence durationInFrames={HOOK_BARS * BAR}>
				<AbsoluteFill style={{ overflow: "hidden" }}>
					<Img
						src={staticFile(film.hookFrame)}
						style={{
							width: "100%",
							height: "100%",
							objectFit: "cover",
							transform: `scale(${interpolate(frame, [0, BAR], [1.04, 1.1])})`,
						}}
					/>
					<AbsoluteFill style={{ background: "rgba(8,8,10,0.72)" }} />
					<AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
						<Words lines={film.hook} size={118 * u} start={3} exitAt={HOOK_BARS * BAR - 8} />
					</AbsoluteFill>
				</AbsoluteFill>
			</Sequence>
			{jobs.map((job, i) => {
				const from = at;
				const frames = job.bars * BAR;
				at += frames;
				return (
					<Sequence key={job.id} from={from} durationInFrames={frames}>
						<Footage job={job} frames={frames} />
						<Labels job={job} frames={frames} index={i} />
					</Sequence>
				);
			})}
			{/* End card: icon and name on the bar line, the download line on the last hit. */}
			<Sequence from={cardFrom}>
				<AbsoluteFill style={{ background: ink.bg, alignItems: "center", justifyContent: "center", opacity: cardP }}>
					<Img src={staticFile(film.icon)} style={{ width: 168 * u, height: 168 * u, borderRadius: 38 * u, transform: `scale(${0.92 + 0.08 * cardP})` }} />
					<div style={{ height: 28 * u }} />
					<Words lines={film.card} size={84 * u} start={6} />
					<div style={{ height: 34 * u }} />
					<div
						style={{
							fontFamily: ink.sans,
							fontWeight: 500,
							fontSize: 36 * u,
							color: ink.accent,
							opacity: lineP,
							transform: `translateY(${(1 - lineP) * 12 * u}px)`,
						}}
					>
						{film.cta}
					</div>
				</AbsoluteFill>
			</Sequence>
		</AbsoluteFill>
	);
};
