import csv
import hashlib
import itertools
import json
import math
import statistics
from collections import Counter
from pathlib import Path

base = Path(__file__).resolve().parent
source = base / 'records'
classes = ('tubules', 'branches', 'both')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def metrics(matrix):
    support = [sum(row) for row in matrix]
    predicted = list(map(sum, zip(*matrix)))
    tp = [matrix[i][i] for i in range(3)]
    recall = [t / n for t, n in zip(tp, support)]
    class_f1 = [2*t / (n+p) for t,n,p in zip(tp,support,predicted)]
    return {'n':sum(support), 'accuracy':sum(tp)/sum(support),
            'balanced_accuracy':statistics.mean(recall), 'macro_f1':statistics.mean(class_f1),
            **{f'{c}_recall':v for c,v in zip(classes,recall)},
            **{f'{c}_f1':v for c,v in zip(classes,class_f1)}}


def quantile(values, p):
    index = (len(values)-1)*p
    lo, hi = math.floor(index), math.ceil(index)
    return values[lo] + (index-lo)*(values[hi]-values[lo])


protocol = read_json(source/'protocol.json')
folds = read_json(source/'fold_counts.json')
runs = read_json(source/'completed_runs.json')
status = read_json(source/'progress.json')
assert status['state']=='complete' and status['completed_runs']==len(runs)==24
assert len({r['run'] for r in runs})==24
assert [r['test'] for r in folds]==[s['test'] for s in protocol['splits']]
by_fold = {f['test']:f for f in folds}
pair_labels = {}
scores = {}
downloaded = 0
for run in runs:
    folder = source/'runs'/run['run']
    summary = read_json(folder/'summary.json')
    assert summary['run']==run['run'] and summary['by_selection']==run['by_selection']
    assert len(read_json(folder/'training_history.json'))==23
    roi=run['test']
    assert all(run[k]==by_fold[roi][k] for k in ('validation','train'))
    assert run['train_counts']==by_fold[roi]['counts']['train']
    assert run['validation_counts']==by_fold[roi]['counts']['validation']
    for selection,expected in run['by_selection'].items():
        path=folder/f'predictions_{selection}.csv'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==expected['predictions_sha256'],path
        matrix=[[0]*3 for _ in classes]
        labels={}
        with path.open(newline='',encoding='utf-8') as f:
            for row in csv.DictReader(f):
                label,pred=int(row['true_label']),int(row['pred_label'])
                assert row['roi']==roi and row['pair_id'] not in labels
                labels[row['pair_id']]=label
                matrix[label][pred]+=1
        assert labels==pair_labels.setdefault(roi,labels)
        assert matrix==expected['confusion_matrix']
        assert [sum(row) for row in matrix]==by_fold[roi]['counts']['test']
        result=metrics(matrix)
        for key in ('macro_f1','balanced_accuracy'):
            assert math.isclose(result[key],expected[key],abs_tol=1e-12)
        assert math.isclose(result['accuracy']*100,expected['accuracy_pct'],abs_tol=1e-12)
        scores[selection,run['model'],roi,run['resolution']]=(result,run['gpu'],expected['best_epoch'])
        downloaded+=1
assert downloaded==48
pairs=[]
for selection,model,roi,level in sorted(scores):
    if level!='HR': continue
    hr,gpu_hr,ep_hr=scores[selection,model,roi,'HR']
    x2,gpu_x2,ep_x2=scores[selection,model,roi,'x2']
    pairs.append(dict(selection=selection,model=model,test_roi=roi,validation_roi=by_fold[roi]['validation'],n_test=hr['n'],
                      gpu_hr=gpu_hr,gpu_x2=gpu_x2,checkpoint_epoch_hr=ep_hr,checkpoint_epoch_x2=ep_x2,
                      **{f'hr_{k}':v for k,v in hr.items() if k!='n'},
                      **{f'x2_{k}':v for k,v in x2.items() if k!='n'},
                      **{f'delta_{k}':x2[k]-v for k,v in hr.items() if k!='n'}))

aggregate=[]
for selection,model in sorted({(r['selection'],r['model']) for r in pairs}):
    group=[r for r in pairs if (r['selection'],r['model'])==(selection,model)]
    assert len(group)==6
    for key in ('macro_f1','balanced_accuracy','accuracy','tubules_recall','branches_recall','both_recall'):
        delta=[r[f'delta_{key}'] for r in group]
        bootstrap=sorted(map(statistics.mean,itertools.product(delta,repeat=6)))
        aggregate.append(dict(selection=selection,model=model,metric=key,
                              hr_mean=statistics.mean(r[f'hr_{key}'] for r in group),
                              x2_mean=statistics.mean(r[f'x2_{key}'] for r in group),
                              mean_delta=statistics.mean(delta),median_delta=statistics.median(delta),
                              min_delta=min(delta),max_delta=max(delta),x2_higher=sum(x>0 for x in delta),
                              roi_bootstrap_p025=quantile(bootstrap,.025),roi_bootstrap_p975=quantile(bootstrap,.975),
                              mixed_gpu_pairs=sum(r['gpu_hr']!=r['gpu_x2'] for r in group)))
baselines=[]
for roi,f in sorted(by_fold.items()):
    row=dict(test_roi=roi,validation_roi=f['validation'],train_rois=' '.join(f['train']))
    for split,counts in f['counts'].items():
        row.update({f'{split}_{name}':n for name,n in zip(classes,counts)})
    test=f['counts']['test']
    for label,counts in [('test_majority',test),('train_majority',f['counts']['train'])]:
        cls=max(range(3),key=lambda k:counts[k])
        m=metrics([[n if j==cls else 0 for j in range(3)] for n in test])
        row.update({f'{label}_class':classes[cls],**{f'{label}_{k}':m[k] for k in ('accuracy','macro_f1','balanced_accuracy')}})
    baselines.append(row)
write_csv(base/'paired_roi_verified.csv',pairs)
write_csv(base/'paired_roi_summary_verified.csv',aggregate)
write_csv(base/'roi_support_and_majority_baselines.csv',baselines)
print(f'Verified {downloaded} prediction files against saved SHA-256, paired IDs, confusion matrices and derived scores.')
for row in aggregate:
    if row['metric'] in ('macro_f1','balanced_accuracy'): print(row)
print('GPU by run:',dict(Counter(r['gpu'] for r in runs)))

