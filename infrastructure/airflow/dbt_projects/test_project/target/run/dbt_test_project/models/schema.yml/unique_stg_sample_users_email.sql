select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
    

select
    email as unique_field,
    count(*) as n_records

from "intellibooks"."dbt_test"."stg_sample_users"
where email is not null
group by email
having count(*) > 1



      
    ) dbt_internal_test