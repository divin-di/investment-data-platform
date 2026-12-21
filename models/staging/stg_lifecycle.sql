select trade_id, version,
       min(case when stage = 'ALLOCATED' then event_at end) as allocated_at,
       min(case when stage = 'CONFIRMED' then event_at end) as confirmed_at,
       min(case when stage = 'AFFIRMED' then event_at end) as affirmed_at
from {{ ref('raw_lifecycle_events') }}
group by trade_id, version
