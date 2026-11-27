import { useState, type FormEvent } from "react";
import { BookOpen, Plus, RefreshCw, Search, Upload } from "lucide-react";
import { PageHeader } from "@/shared/ui/page-header";
import { Button } from "@/shared/ui/button";
import { Card, CardContent } from "@/shared/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/shared/ui/dialog";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { Textarea } from "@/shared/ui/textarea";
import { errorMessage } from "@/shared/api";
import {
  type KnowledgeItem,
  useImportKnowledge,
  useKnowledge,
  useRebuildKnowledgeIndex,
  useSaveKnowledge,
} from "../api/knowledge";

// 知识库：结构化关键词检索 + 新建/编辑 + 导入 + 重建索引（为空不阻塞主流程）
export function KnowledgePage() {
  const [q, setQ] = useState("");
  // 提交搜索时才更新查询词：输入过程中不逐字请求
  const [submittedQ, setSubmittedQ] = useState("");
  const knowledgeQuery = useKnowledge(submittedQ);
  const items = knowledgeQuery.data ?? [];
  const loading = knowledgeQuery.isPending;
  const saveKnowledge = useSaveKnowledge();
  const importKnowledge = useImportKnowledge();
  const rebuildIndex = useRebuildKnowledgeIndex();
  const [editing, setEditing] = useState<KnowledgeItem | null>(null);
  const [creating, setCreating] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [importResult, setImportResult] = useState("");
  const error = saveError || (knowledgeQuery.isError ? errorMessage(knowledgeQuery.error, "知识库加载失败，请稍后重试") : "");

  async function handleSave(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const title = String(form.get("title") || "").trim();
    const body = {
      title,
      // 后端以「标题 + 问题」去重；未填问题时沿用标题
      question: String(form.get("question") || "").trim() || title,
      standard_answer: String(form.get("standard_answer") || "").trim() || null,
      category: String(form.get("category") || "").trim() || null,
      tech_tags: String(form.get("tech_tags") || "")
        .split(/[,，]/)
        .map((tag) => tag.trim())
        .filter(Boolean),
    };
    setSaveError("");
    try {
      await saveKnowledge.mutateAsync({ id: editing?.item_id ?? null, body });
      setEditing(null);
      setCreating(false);
    } catch (err) {
      setSaveError(errorMessage(err, "保存失败"));
    }
  }

  async function handleImport(e: FormEvent<HTMLInputElement>) {
    const input = e.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    try {
      const res = await importKnowledge.mutateAsync(file);
      setImportResult(`导入完成：新增 ${res.result.created}，更新 ${res.result.updated}，跳过 ${res.result.skipped}，失败 ${res.result.failed}`);
    } catch (err) {
      setImportResult(errorMessage(err, "导入失败"));
    }
    input.value = "";
  }


  return (
    <>
      <PageHeader
        title="知识库"
        description="个人面试知识沉淀，检索结果作为回答与准备包的辅助证据。"
        actions={
          <>
            <label className="cursor-pointer">
              <Button variant="outline" size="sm" asChild>
                <span>
                  <Upload />
                  导入文件
                </span>
              </Button>
              <input type="file" accept=".json,.md,.txt" className="sr-only" onChange={handleImport} />
            </label>
            <Button
              variant="outline"
              size="sm"
              onClick={async () => {
                try {
                  const res = await rebuildIndex.mutateAsync();
                  setImportResult(`索引已重建（检查 ${res.checked} 条）`);
                } catch (err) {
                  setImportResult(errorMessage(err, "重建失败"));
                }
              }}
            >
              <RefreshCw />
              重建索引
            </Button>
            <Button size="sm" onClick={() => setCreating(true)}>
              <Plus />
              新建条目
            </Button>
          </>
        }
      />
      <div className="flex flex-col gap-4 px-4 py-5 md:px-6">
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setSubmittedQ(q.trim());
          }}
        >
          <div className="relative max-w-md flex-1">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-faint" />
            <Input
              className="pl-9"
              placeholder="搜索标题、内容、标签…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          <Button type="submit" variant="outline">
            搜索
          </Button>
        </form>
        {importResult ? <p className="text-sm text-muted-foreground">{importResult}</p> : null}
        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        ) : null}

        {loading ? (
          <p className="text-sm text-faint">加载中…</p>
        ) : items.length === 0 ? (
          <Card>
            <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
              <BookOpen className="size-8 text-faint" />
              <p className="text-sm text-muted-foreground">没有匹配的知识条目。知识库为空不会阻塞准备包与实战。</p>
            </CardContent>
          </Card>
        ) : (
          <div className="flex flex-col divide-y divide-border rounded-lg border border-border bg-card">
            {items.map((item, idx) => (
              <button
                type="button"
                key={item.item_id ?? idx}
                className="flex flex-col gap-1 px-4 py-3 text-left transition-colors hover:bg-accent"
                onClick={() => setEditing(item)}
              >
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">{item.title}</span>
                  {item.tech_tags.map((tag) => (
                    <span key={tag} className="rounded-sm bg-muted px-1.5 py-0.5 text-xs text-muted-foreground">
                      {tag}
                    </span>
                  ))}
                  {item.category ? (
                    <span className="rounded-sm border border-border px-1.5 py-0.5 text-xs text-muted-foreground">
                      {item.category}
                    </span>
                  ) : null}
                </div>
                {item.summary && item.summary !== item.title ? (
                  <p className="line-clamp-2 text-xs text-muted-foreground">{item.summary}</p>
                ) : null}
              </button>
            ))}
          </div>
        )}
      </div>

      <Dialog
        open={creating || editing != null}
        onOpenChange={(open) => {
          if (!open) {
            setCreating(false);
            setEditing(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing ? "编辑条目" : "新建条目"}</DialogTitle>
            <DialogDescription>内容将用于准备包与实时辅助的证据检索。</DialogDescription>
          </DialogHeader>
          <form className="flex flex-col gap-3" onSubmit={handleSave}>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="title">标题 *</Label>
              <Input id="title" name="title" required defaultValue={editing?.title ?? ""} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="question">面试问题</Label>
              <Input
                id="question"
                name="question"
                placeholder="留空则与标题相同"
                defaultValue={editing && editing.question !== editing.title ? editing.question : ""}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="standard_answer">参考答案</Label>
              <Textarea id="standard_answer" name="standard_answer" rows={6} defaultValue={editing?.standard_answer ?? ""} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="category">分类</Label>
                <Input id="category" name="category" defaultValue={editing?.category ?? ""} />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="tech_tags">技术标签</Label>
                <Input
                  id="tech_tags"
                  name="tech_tags"
                  placeholder="逗号分隔"
                  defaultValue={editing?.tech_tags.join("，") ?? ""}
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setCreating(false);
                  setEditing(null);
                }}
              >
                取消
              </Button>
              <Button type="submit">保存</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
