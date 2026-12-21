select * from {{ ref('mart_release_gate') }}
where (blocking_exceptions>0 and release_status<>'HELD')
   or (blocking_exceptions=0 and release_status<>'READY_FOR_REVIEW')
