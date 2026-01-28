select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
    



select name
from "intellibooks"."dbt_test"."stg_sample_users"
where name is null



      
    ) dbt_internal_test