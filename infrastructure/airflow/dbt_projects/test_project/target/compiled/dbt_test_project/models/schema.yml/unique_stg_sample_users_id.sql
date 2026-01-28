
    
    

select
    id as unique_field,
    count(*) as n_records

from "intellibooks"."dbt_test"."stg_sample_users"
where id is not null
group by id
having count(*) > 1


