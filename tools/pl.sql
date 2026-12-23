SELECT id,time,state,LEFT(info,80) q FROM information_schema.processlist WHERE command<>'Sleep' ORDER BY time DESC LIMIT 10;
