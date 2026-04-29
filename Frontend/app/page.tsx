"use client";

import { useState } from "react";

export default function Home() {
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const extractLinks = (text: string) => {
    const regex = /https:\/\/drive\.google\.com\/file\/d\/[^\s]+/g;
    return text.match(regex) || [];
  };

  const handleSubmit = async () => {
    const links = extractLinks(input);

    if (links.length === 0) {
      alert("Không có link hợp lệ");
      return;
    }

    setLoading(true);

    await fetch("http://localhost:3001/download", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ links }),
    });

    // 🔥 polling an toàn
    const interval = setInterval(async () => {
      try {
        const res = await fetch("http://localhost:3001/status");
        const data = await res.json();

        if (data.done) {
          clearInterval(interval);
          window.location.reload();
        }
      } catch (err) {
        console.log("Backend chưa sẵn sàng...");
      }
    }, 3000);
  };

  return (
    <div style={styles.container}>
      <h1>Drive Downloader</h1>

      <textarea
        style={styles.textarea}
        placeholder="Paste list link..."
        value={input}
        onChange={(e) => setInput(e.target.value)}
      />

      <button style={styles.button} onClick={handleSubmit} disabled={loading}>
        {loading ? "Đang tải..." : "Download"}
      </button>
    </div>
  );
}

const styles = {
  container: {
    width: "90%",
    maxWidth: 1200,
    margin: "40px auto",
  },
  textarea: {
    width: "100%",
    height: "50vh",
    padding: 12,
    borderRadius: 10,
    border: "1px solid #ccc",
  },
  button: {
    marginTop: 20,
    padding: "12px 20px",
    background: "#0070f3",
    color: "#fff",
    border: "none",
    borderRadius: 8,
    cursor: "pointer",
  },
};
