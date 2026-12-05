"""Re-run each task's official tests/grade.py grade(key, envelope) on the recorded signed ledgers."""
import importlib.util, json, sys, glob, os, collections
tasks_dir, runs_dir, out = sys.argv[1:4]
slugs = sorted(os.listdir(tasks_dir))
def task_for(trial):
    p = trial.split('__')[0]; m = [s for s in slugs if s.startswith(p)]; assert len(m) == 1, (p, m); return m[0]
results, summary = {}, collections.Counter()
for det in sorted(glob.glob(f'{runs_dir}/final_sales_50_results/*/*/verifier/details.json')):
    vdir = os.path.dirname(det); tdir = os.path.dirname(vdir); job, trial = tdir.split('/')[-2:]
    slug = task_for(trial); tests = os.path.join(tasks_dir, slug, 'tests')
    for mod in ('wire', 'narrative', 'grade_mod'): sys.modules.pop(mod, None)
    sys.path.insert(0, tests)
    try:
        spec = importlib.util.spec_from_file_location('grade_mod', os.path.join(tests, 'grade.py')); g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
        key = g.load_json(open(os.path.join(tests, 'key.json'), 'rb').read())
        env = g.load_json(open(os.path.join(vdir, 'commitments.json'), 'rb').read())
        try: r = g.grade(key, env)
        except Exception as e: r = {'reward': 0, 'stage_accuracy': 0, 'signature_verified': False, 'error': str(e)[:200]}
    finally:
        sys.path.remove(tests)
    rec = json.load(open(det)); same = r == rec
    summary[(job.split('-')[1], same)] += 1
    results[f'{job}/{trial}'] = {'slug': slug, 'regraded': r, 'recorded_equal': same}
    if not same: print('MISMATCH', job, trial, {k: (r.get(k), rec.get(k)) for k in set(r) | set(rec) if r.get(k) != rec.get(k)})
json.dump(results, open(out, 'w'))
print(dict(summary))
