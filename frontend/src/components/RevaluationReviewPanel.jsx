import React, { useState } from "react";
import { RefreshCw, Check, X } from "lucide-react";
import api from "../api/client";

export default function RevaluationReviewPanel({ revals, apiPrefix, onReviewed, notify }) {
  const [editMap, setEditMap] = useState({});
  const [busyId, setBusyId] = useState(null);

  const getDraft = (rv) =>
    editMap[rv.id] || {
      updated_marks: rv.expected_marks ?? rv.current_marks ?? "",
      reviewer_remarks: "",
    };

  const handleReview = async (rv, action) => {
    const draft = getDraft(rv);
    setBusyId(rv.id);
    try {
      const res = await api.post(`${apiPrefix}/revaluations/${rv.id}/review`, {
        action,
        updated_marks:
          action === "APPROVE" && draft.updated_marks !== "" && draft.updated_marks !== null
            ? Number(draft.updated_marks)
            : null,
        reviewer_remarks: draft.reviewer_remarks || null,
        send_notifications: true,
      });
      notify(res.data.message);
      if (onReviewed) await onReviewed();
    } catch (err) {
      notify(err.response?.data?.detail || "Could not review revaluation request.", "error");
    } finally {
      setBusyId(null);
    }
  };

  const pendingCount = (revals || []).filter((r) => r.status === "PENDING").length;

  return (
    <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <RefreshCw className="w-5 h-5 text-[#081B4B]" />
          <div>
            <h3 className="font-bold text-[#081B4B] text-base sm:text-lg">
              Student Marks Re-Entry &amp; Revaluation Requests ({pendingCount} Pending)
            </h3>
            <p className="text-xs text-slate-500">
              Review student requests, enter updated marks (automatically republishes Marks Card &amp; alerts student), or reject.
            </p>
          </div>
        </div>
      </div>

      {(!revals || revals.length === 0) ? (
        <div className="p-6 text-center text-xs text-slate-500 border rounded-xl bg-slate-50">
          No student re-entry or revaluation requests raised yet.
        </div>
      ) : (
        <div className="overflow-x-auto border rounded-xl">
          <table className="w-full text-xs">
            <thead className="bg-[#081B4B] text-white">
              <tr>
                <th className="p-2.5 text-left">Student</th>
                <th className="p-2.5 text-left">Exam &amp; Subject</th>
                <th className="p-2.5 text-center">Type</th>
                <th className="p-2.5 text-center">Current / Expected</th>
                <th className="p-2.5 text-left">Reason</th>
                <th className="p-2.5 text-left">Review &amp; Updated Marks</th>
              </tr>
            </thead>
            <tbody>
              {revals.map((rv) => {
                const draft = getDraft(rv);
                return (
                  <tr key={rv.id} className="border-t align-top">
                    <td className="p-2.5">
                      <div className="font-bold text-[#081B4B]">{rv.student_name} ({rv.student_code})</div>
                      <div className="text-[11px] text-slate-500">{rv.class_name}</div>
                    </td>
                    <td className="p-2.5">
                      <div className="font-semibold">{rv.exam_name}</div>
                      <div className="text-slate-600">{rv.subject_name}</div>
                    </td>
                    <td className="p-2.5 text-center font-bold">{rv.request_type.replace("_", " ")}</td>
                    <td className="p-2.5 text-center">
                      <div>Cur: <strong>{rv.current_marks ?? "-"}</strong>{rv.max_marks ? ` / ${rv.max_marks}` : ""}</div>
                      <div className="text-slate-500">Exp: {rv.expected_marks ?? "-"}</div>
                    </td>
                    <td className="p-2.5 max-w-[220px]">{rv.reason}</td>
                    <td className="p-2.5">
                      {rv.status === "PENDING" ? (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <input
                            type="number"
                            min="0"
                            max={rv.max_marks || 500}
                            step="0.5"
                            placeholder="New Marks"
                            value={draft.updated_marks}
                            onChange={(e) => setEditMap({ ...editMap, [rv.id]: { ...draft, updated_marks: e.target.value } })}
                            className="w-20 rounded border px-2 py-1 font-bold"
                          />
                          <input
                            placeholder="Remarks (optional)"
                            value={draft.reviewer_remarks}
                            onChange={(e) => setEditMap({ ...editMap, [rv.id]: { ...draft, reviewer_remarks: e.target.value } })}
                            className="w-36 rounded border px-2 py-1"
                          />
                          <button
                            type="button"
                            disabled={busyId === rv.id}
                            onClick={() => handleReview(rv, "APPROVE")}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-700 hover:bg-emerald-800 text-white font-bold"
                          >
                            <Check className="w-3 h-3" /> Approve
                          </button>
                          <button
                            type="button"
                            disabled={busyId === rv.id}
                            onClick={() => handleReview(rv, "REJECT")}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-red-700 hover:bg-red-800 text-white font-bold"
                          >
                            <X className="w-3 h-3" /> Reject
                          </button>
                        </div>
                      ) : (
                        <div>
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            rv.status === "APPROVED" ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-700"
                          }`}>
                            {rv.status}{rv.updated_marks != null ? ` • Updated: ${rv.updated_marks}` : ""}
                          </span>
                          {rv.reviewer_remarks && <div className="text-[11px] text-slate-600 mt-0.5">{rv.reviewer_remarks}</div>}
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
