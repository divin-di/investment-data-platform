select c.as_of_date,c.cutoff,c.manifest_sha256,count(e.control_id) as blocking_exceptions,
       case when count(e.control_id)=0 then 'READY_FOR_REVIEW' else 'HELD' end as release_status
from {{ ref('raw_run_context') }} c left join {{ ref('mart_exceptions') }} e on 1=1
group by c.as_of_date,c.cutoff,c.manifest_sha256
