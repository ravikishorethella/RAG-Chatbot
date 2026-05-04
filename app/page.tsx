"use client";

import { useState } from "react";

export default function Home() {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);

  const handleChat = async () => {
    if (!query) return;
    setLoading(true);
    try {
      // We point to localhost:8000 where your FastAPI is running
      // const res = await fetch(`http://127.0.0.1:8000/api/chat?query=${encodeURIComponent(query)}`);
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
      const res = await fetch(`${apiUrl}/api/chat?query=${encodeURIComponent(query)}`);
      const data = await res.json();
      setAnswer(data.answer || data.error);
    } catch (err) {
      setAnswer("Failed to connect to the backend server.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-gray-50 flex flex-col items-center p-8">
      <div className="max-w-2xl w-full space-y-8">
        <div className="text-center">
          <h1 className="text-4xl font-bold text-blue-600">Java Interview Coach AI</h1>
          <p className="text-gray-500 mt-2">Querying your personal technical notes in Neon</p>
        </div>

        <div className="bg-white p-6 rounded-xl shadow-md border border-gray-200">
          <textarea
            className="w-full p-4 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none text-black"
            rows={3}
            placeholder="Ask a technical question (e.g., Explain the Spring Bean Lifecycle)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button
            onClick={handleChat}
            disabled={loading}
            className={`mt-4 w-full py-3 rounded-lg font-semibold text-white transition ${
              loading ? "bg-gray-400" : "bg-blue-600 hover:bg-blue-700"
            }`}
          >
            {loading ? "Searching Notes..." : "Ask Coach"}
          </button>
        </div>

        {answer && (
          <div className="bg-blue-50 p-6 rounded-xl border border-blue-100">
            <h2 className="text-sm font-bold text-blue-800 uppercase tracking-wider">Coach's Answer</h2>
            <div className="mt-2 text-gray-800 leading-relaxed whitespace-pre-wrap">
              {answer}
            </div>
          </div>
        )}
      </div>
    </main>
  );
}