import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";

const STRUCTURES = {
  upper_skull: { label: "上颌/颅骨", color: 0x94a3b8 },
  mandible: { label: "下颌骨", color: 0xb98746 },
  upper_teeth: { label: "上牙", color: 0xf8fafc },
  lower_teeth: { label: "下牙", color: 0xf7e7b7 },
  mandibular_canal: { label: "下颌管", color: 0xef4444 },
};

function meshKey(name) {
  return name.replace(/\.stl$/i, "");
}

function colorHex(value) {
  return `#${value.toString(16).padStart(6, "0")}`;
}

export default function MeshScene3D({ jobId, meshNames }) {
  const mountRef = useRef(null);
  const sceneStateRef = useRef(null);
  const [visible, setVisible] = useState({});
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");

  const stlNames = useMemo(() => meshNames?.filter((name) => name.endsWith(".stl")) ?? [], [meshNames]);
  const structureKeys = stlNames.map(meshKey);

  useEffect(() => {
    const next = {};
    for (const name of stlNames) next[meshKey(name)] = true;
    setVisible(next);
  }, [stlNames]);

  const resetView = () => {
    const state = sceneStateRef.current;
    if (!state) return;
    const { camera, controls, maxDim } = state;
    controls.target.set(0, 0, 0);
    camera.up.set(0, 0, 1);
    camera.position.set(maxDim * 1.35, -maxDim * 1.7, maxDim * 1.1);
    camera.near = maxDim / 100;
    camera.far = maxDim * 100;
    camera.updateProjectionMatrix();
    controls.update();
  };

  useEffect(() => {
    const state = sceneStateRef.current;
    if (!state) return;
    for (const [key, mesh] of Object.entries(state.meshes)) {
      mesh.visible = visible[key] ?? true;
    }
  }, [visible]);

  useEffect(() => {
    sceneStateRef.current?.dispose?.();
    sceneStateRef.current = null;
    const mount = mountRef.current;
    if (!mount || !jobId || !stlNames.length) {
      setMessage(jobId ? "该任务还没有可显示的三维模型，请先导出结果" : "请先上传或加载一个任务");
      return undefined;
    }

    let cancelled = false;
    let animationId = 0;
    setLoading(true);
    setMessage("正在加载三维模型...");

    (async () => {
      const width = mount.clientWidth;
      const height = mount.clientHeight || 280;
      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0xf8fafc);

      const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 5000);
      camera.up.set(0, 0, 1);

      const renderer = new THREE.WebGLRenderer({ antialias: true });
      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      mount.innerHTML = "";
      mount.appendChild(renderer.domElement);

      const controls = new OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.dampingFactor = 0.08;
      controls.rotateSpeed = 0.72;
      controls.zoomSpeed = 0.85;
      controls.panSpeed = 0.7;
      controls.screenSpacePanning = true;
      controls.mouseButtons = {
        LEFT: THREE.MOUSE.ROTATE,
        MIDDLE: THREE.MOUSE.DOLLY,
        RIGHT: THREE.MOUSE.PAN,
      };
      controls.touches = {
        ONE: THREE.TOUCH.ROTATE,
        TWO: THREE.TOUCH.DOLLY_PAN,
      };

      scene.add(new THREE.HemisphereLight(0xffffff, 0xdbeafe, 1.25));
      const keyLight = new THREE.DirectionalLight(0xffffff, 1.1);
      keyLight.position.set(160, -180, 260);
      scene.add(keyLight);
      const fillLight = new THREE.DirectionalLight(0xb8d4ff, 0.8);
      fillLight.position.set(-180, 140, 80);
      scene.add(fillLight);

      const loader = new STLLoader();
      const group = new THREE.Group();
      const meshes = {};
      const base = `/api/jobs/${jobId}/meshes`;

      for (const name of stlNames) {
        const key = meshKey(name);
        const res = await fetch(`${base}/${encodeURIComponent(name)}?v=${jobId}`, { cache: "no-store" });
        if (!res.ok || cancelled) continue;
        const buffer = await res.arrayBuffer();
        if (!buffer.byteLength) continue;
        const geom = loader.parse(buffer);
        if (cancelled) return;
        geom.computeVertexNormals();
        const mat = new THREE.MeshStandardMaterial({
          color: STRUCTURES[key]?.color ?? 0x94a3b8,
          roughness: 0.44,
          metalness: 0.03,
          transparent: key === "upper_skull",
          opacity: key === "upper_skull" ? 0.48 : 1,
          side: THREE.DoubleSide,
        });
        const mesh = new THREE.Mesh(geom, mat);
        mesh.visible = visible[key] ?? true;
        meshes[key] = mesh;
        group.add(mesh);
      }

      if (cancelled) {
        renderer.dispose();
        mount.innerHTML = "";
        return;
      }

      scene.add(group);
      const box = new THREE.Box3().setFromObject(group);
      const size = box.getSize(new THREE.Vector3());
      const center = box.getCenter(new THREE.Vector3());
      group.position.sub(center);
      const maxDim = Math.max(size.x, size.y, size.z, 1);

      sceneStateRef.current = {
        camera,
        controls,
        maxDim,
        meshes,
        dispose: () => {
          cancelAnimationFrame(animationId);
          controls.dispose();
          group.traverse((obj) => {
            if (obj.geometry) obj.geometry.dispose();
            if (obj.material) obj.material.dispose();
          });
          renderer.dispose();
          mount.innerHTML = "";
        },
      };
      resetView();

      const grid = new THREE.GridHelper(maxDim * 1.3, 10, 0xcbd5e1, 0xe2e8f0);
      grid.rotation.x = Math.PI / 2;
      grid.position.z = -maxDim * 0.52;
      scene.add(grid);

      const tick = () => {
        animationId = requestAnimationFrame(tick);
        controls.update();
        renderer.render(scene, camera);
      };
      tick();

      const onResize = () => {
        if (!mountRef.current) return;
        const nextWidth = mountRef.current.clientWidth;
        const nextHeight = mountRef.current.clientHeight || 280;
        camera.aspect = nextWidth / nextHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(nextWidth, nextHeight);
      };
      window.addEventListener("resize", onResize);
      const resizeObserver = new ResizeObserver(onResize);
      resizeObserver.observe(mount);
      const disposeBase = sceneStateRef.current.dispose;
      sceneStateRef.current.dispose = () => {
        window.removeEventListener("resize", onResize);
        resizeObserver.disconnect();
        disposeBase();
      };
      setLoading(false);
      setMessage("");
    })().catch((e) => {
      setLoading(false);
      setMessage(`三维模型加载失败：${e.message || e}`);
    });

    return () => {
      cancelled = true;
      sceneStateRef.current?.dispose?.();
      sceneStateRef.current = null;
    };
  }, [jobId, stlNames]);

  return (
    <div className="grid h-full grid-rows-[auto_1fr]">
      <div className="flex items-center gap-2 border-b border-slate-200 px-3 py-2">
        {structureKeys.map((key) => (
          <label
            key={key}
            className="flex cursor-pointer items-center gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700 hover:bg-slate-50"
          >
            <input
              type="checkbox"
              checked={visible[key] ?? true}
              onChange={(e) => setVisible((prev) => ({ ...prev, [key]: e.target.checked }))}
            />
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: colorHex(STRUCTURES[key]?.color ?? 0x94a3b8) }} />
            {STRUCTURES[key]?.label ?? key}
          </label>
        ))}
        <button
          type="button"
          onClick={resetView}
          className="ml-auto rounded-md border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          重置视角
        </button>
      </div>
      <div className="relative min-h-0">
        <div ref={mountRef} className="h-full w-full" />
        {(loading || message) && (
          <div className="absolute inset-0 flex items-center justify-center bg-white/75 text-sm text-slate-500">
            {message || "正在加载..."}
          </div>
        )}
        <div className="pointer-events-none absolute bottom-3 left-3 rounded-md border border-slate-200 bg-white/90 px-3 py-2 text-xs text-slate-500 shadow-sm">
          左键旋转 · 右键平移 · 滚轮缩放
        </div>
      </div>
    </div>
  );
}
