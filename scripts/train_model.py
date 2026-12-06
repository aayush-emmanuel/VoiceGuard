"""Train a small real local TF-IDF/logistic model; export non-executable JSON."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.linear_model import LogisticRegression
import sklearn

ROOT=Path(__file__).resolve().parents[1]
LABELS=['INT-001','RBI-002']


def train():
    raw=(ROOT/'datasets/semantic/development.jsonl').read_bytes()
    rows=[json.loads(line) for line in raw.decode().splitlines()]
    features=FeatureUnion([('word',TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)),
                           ('char',TfidfVectorizer(analyzer='char',ngram_range=(3,5),sublinear_tf=True))])
    x=features.fit_transform([r['text'] for r in rows])
    components=[]
    for name,vectorizer in features.transformer_list:
        components.append(dict(name=name,vocabulary=vectorizer.vocabulary_,idf=vectorizer.idf_.tolist(),
                               ngram_range=list(vectorizer.ngram_range)))
    classifiers={}
    for label in LABELS:
        y=np.array([int(label in r['labels']) for r in rows])
        clf=LogisticRegression(C=10,class_weight='balanced',random_state=42,max_iter=1000,solver='liblinear').fit(x,y)
        classifiers[label]=dict(weights=clf.coef_[0].tolist(),intercept=float(clf.intercept_[0]))
    artifact=dict(version='1.0.0',training_sha256=hashlib.sha256(raw).hexdigest(),sklearn_version=sklearn.__version__,
                  training_count=len(rows),human_reviewed_count=0,components=components,classifiers=classifiers,
                  thresholds={'positive':0.8,'negative':0.2,'min_word_coverage':0.4},
                  limitations='Small original English dataset. Scores are not calibrated probabilities. Abstain on ambiguity and out-of-domain input.')
    target=ROOT/'models/semantic.json'; target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(artifact,sort_keys=True,separators=(',',':'))+'\n',encoding='utf-8')
    # Verify exported independent scorer agrees with trained sklearn model on training features.
    sys.path.insert(0,str(ROOT/'src'))
    from voiceguard.semantic import SemanticModel
    exported=SemanticModel.load(target)
    errors=[]
    for row,vector in zip(rows,x):
        scores=exported.scores(row['text'])
        for label,params in classifiers.items():
            z=(vector @ np.array(params['weights'])).item()+params['intercept']
            expected=1/(1+np.exp(-z))
            errors.append(abs(expected-scores[label]))
    if max(errors)>1e-10: raise AssertionError('Exported scorer differs from sklearn')
    print(json.dumps({'training_rows':len(rows),'max_export_error':max(errors),'artifact_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}))


if __name__=='__main__': train()
