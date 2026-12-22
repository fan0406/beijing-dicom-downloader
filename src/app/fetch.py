# Runs in the user's isolated ct-dicom environment, one process per attempt.
import asyncio,json,sys
from pathlib import Path
from urllib.parse import urlsplit
import os,certifi
os.environ['SSL_CERT_FILE']=certifi.where()
from ct_dicom_exporter.providers import hinacom as h

url,pw,out,parallel=json.load(sys.stdin)
host=urlsplit(url).hostname
if host not in ('cyemis.bjcyh.mobi','bjsyxpt.medicalimagecloud.com'):
    raise ValueError('unsupported hospital')
# Support the hospital's own viewer origin, retaining Hinacom's HTTPS checks.
original=h._is_allowed_hinacom_host
h._is_allowed_hinacom_host=lambda name: name==host or original(name)
class Images(h.HinacomProvider):
    excluded=0
    expected=0
    def _to_summary(self,dataset):
        series=[]
        for s in dataset['displaySets']:
            if str(s.get('modality','')).upper()=='SR':
                self.excluded+=len(s.get('images') or [])
            else:
                series.append(s)
                self.expected+=len(s.get('images') or [])
        return super()._to_summary(dict(dataset,displaySets=series))
provider=Images()
async def main():
    task=asyncio.create_task(provider.download_study(url,Path(out),password=pw,concurrency=parallel))
    if os.name=='nt':
        stop=Path.cwd()/('cancel-'+str(os.getpid()))
        while not task.done():
            if stop.exists():
                task.cancel()
                break
            await asyncio.sleep(.15)
    return await task
stats=asyncio.run(main())
print(json.dumps(dict(total=stats['total'],expected=provider.expected,excluded=provider.excluded,
    done=stats['downloaded']+stats['skipped'],failed=len(stats['failed']))))
