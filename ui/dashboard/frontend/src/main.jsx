import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import Dashboard from "./Dashboard.jsx";
import "./styles.css";

// Streamlit component protocol: the iframe talks to the app with postMessage
const send = (type, data = {}) =>
  window.parent.postMessage({ isStreamlitMessage: true, type, ...data }, "*");

function App() {
  const [args, setArgs] = useState(null);
  const root = useRef(null);

  useEffect(() => {
    const onMessage = (event) => {
      if (event.data?.type !== "streamlit:render") return;
      document.documentElement.dataset.theme = event.data.theme?.base || "light";
      setArgs(event.data.args);
    };
    window.addEventListener("message", onMessage);
    send("streamlit:componentReady", { apiVersion: 1 });
    const observer = new ResizeObserver(() =>
      send("streamlit:setFrameHeight", { height: root.current.offsetHeight + 8 })
    );
    observer.observe(root.current);
    return () => {
      window.removeEventListener("message", onMessage);
      observer.disconnect();
    };
  }, []);

  return <div ref={root}>{args && <Dashboard candidates={args.candidates} />}</div>;
}

createRoot(document.getElementById("root")).render(<App />);
