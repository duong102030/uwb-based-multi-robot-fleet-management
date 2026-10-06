sim=require('sim')
local robots={}
local commands={}
local received=-100
local settings={dt_s=0.05,command_timeout_s=0.3,half_length_m=0.23,half_width_m=0.22,wheel_radius_m=0.075}
local robotCount=3
local zoneHandles={}
local labelHandles={}
local paths={}
function configure(count,c)
    robotCount=count
    settings=c
    sim.setFloatParam(sim.floatparam_simulation_time_step,c.dt_s)
    robots={}
    for i=1,10 do
        local id=string.format('AMR_%02d',i)
        local h=sim.getObject('/Warehouse/Robots/'..id)
        sim.setModelProperty(h,i<=count and 0 or sim.modelproperty_not_visible)
        sim.setObjectInt32Param(sim.getObject('/Warehouse/UWB/Estimate_'..i),sim.objintparam_visibility_layer,i<=count and 1 or 0)
        if i<=count then
            local sensors={}
            for j=1,4 do sensors[j]=sim.getObject('/Warehouse/Robots/'..id..'/Sensor_'..j) end
            local wheels={}
            for _,n in ipairs({'FL','FR','RL','RR'}) do wheels[#wheels+1]=sim.getObject('/Warehouse/Robots/'..id..'/WheelJoint_'..n) end
            local collection=sim.createCollection(0)
            sim.addItemToCollection(collection,sim.handle_tree,sim.getObject('/Warehouse/Racks'),0)
            sim.addItemToCollection(collection,sim.handle_tree,sim.getObject('/Warehouse/Environment/Walls'),0)
            sim.addItemToCollection(collection,sim.handle_single,sim.getObject('/Warehouse/Obstacle'),0)
            for k=1,count do if k~=i then sim.addItemToCollection(collection,sim.handle_single,sim.getObject('/Warehouse/Robots/'..string.format('AMR_%02d',k)),0) end end
            robots[id]={handle=h,sensors=sensors,wheels=wheels,collection=collection,estimate=sim.getObject('/Warehouse/UWB/Estimate_'..i)}
        end
    end
    for _,z in ipairs({'X1','X2'}) do zoneHandles[z]=sim.getObject('/Warehouse/Traffic/ConflictZone_'..z) end
end
function sysCall_init()
    configure(robotCount,settings)
    received=-100
    ui=require('simUI')
    panel=ui.create('<ui title="Warehouse Fleet — Python controller" closeable="false" resizable="true" placement="absolute" position="30,80"><label text="Run: python main.py --backend coppelia" id="1"/><label text="Waiting for Fleet Manager" id="2"/><label text="X1 / X2" id="3"/></ui>')
    labels={}
    for id,r in pairs(robots) do
        paths[id]=sim.addDrawingObject(sim.drawing_lines,2,0,-1,5000,{0.2,0.8,0.9})
    end
end
function snapshot()
    local out={time=sim.getSimulationTime(),robots={},collisions={}}
    for id,r in pairs(robots) do
        local p=sim.getObjectPosition(r.handle,sim.handle_world)
        local e=sim.getObjectOrientation(r.handle,sim.handle_world)
        local distances={}
        for j,h in ipairs(r.sensors) do
            local result,d=sim.checkProximitySensor(h,r.collection)
            distances[j]=result>0 and d or 99
        end
        out.robots[id]={pose={p[1],p[2],e[3]},sensors=distances}
        local collided,pair=sim.checkCollision(r.handle,r.collection)
        if collided>0 then
            local other=pair[2]
            out.collisions[#out.collisions+1]={id,sim.getObjectAlias(other,1)}
        end
    end
    return out
end
function apply(cmd,status,zones,estimates)
    commands=cmd
    received=sim.getSimulationTime()
    local text=''
    for i=1,robotCount do
        local id=string.format('AMR_%02d',i)
        text=text..id..'  '..(status[id] or '')..'\n'
        local r=robots[id]
        if estimates[id] then sim.setObjectPosition(r.estimate,sim.handle_world,{estimates[id][1],estimates[id][2],0.05}) end
    end
    if panel then
        ui.setLabelText(panel,2,text)
        local ztext=''
        for _,z in ipairs({'X1','X2'}) do
            local state=zones[z] and zones[z].state or 'FREE'
            local owner=zones[z] and zones[z].owner or '-'
            local colors={FREE={0.2,0.8,0.4},RESERVED={1,0.7,0.15},OCCUPIED={0.95,0.2,0.2},BLOCKED={0.35,0.35,0.4}}
            sim.setShapeColor(zoneHandles[z],nil,sim.colorcomponent_ambient_diffuse,colors[state])
            ztext=ztext..z..': '..state..' / '..owner..'   '
        end
        ui.setLabelText(panel,3,ztext)
    end
end
function obstacle(spec)
    local h=sim.getObject('/Warehouse/Obstacle')
    if spec.x then
        sim.setObjectPosition(h,sim.handle_world,{spec.x,spec.y,0.4})
        sim.setObjectSpecialProperty(h,sim.objectspecialproperty_collidable+sim.objectspecialproperty_measurable+sim.objectspecialproperty_detectable_all)
    else
        sim.setObjectPosition(h,sim.handle_world,{0,0,-5})
        sim.setObjectSpecialProperty(h,0)
    end
end
function sysCall_actuation()
    local dt=sim.getSimulationTimeStep()
    local valid=sim.getSimulationTime()-received<=settings.command_timeout_s
    for id,r in pairs(robots) do
        local c=valid and commands[id] or {0,0,0}
        c=c or {0,0,0}
        local p=sim.getObjectPosition(r.handle,sim.handle_world)
        local o=sim.getObjectOrientation(r.handle,sim.handle_world)
        local nextp={p[1]+c[1]*dt,p[2]+c[2]*dt,p[3]}
        sim.setObjectPosition(r.handle,sim.handle_world,nextp)
        sim.setObjectOrientation(r.handle,sim.handle_world,{0,0,o[3]+c[3]*dt})
        local vx=math.cos(o[3])*c[1]+math.sin(o[3])*c[2]
        local vy=-math.sin(o[3])*c[1]+math.cos(o[3])*c[2]
        local k=settings.half_length_m+settings.half_width_m
        local w={(vx-vy-k*c[3])/settings.wheel_radius_m,(vx+vy+k*c[3])/settings.wheel_radius_m,(vx+vy-k*c[3])/settings.wheel_radius_m,(vx-vy+k*c[3])/settings.wheel_radius_m}
        for j,h in ipairs(r.wheels) do sim.setJointPosition(h,sim.getJointPosition(h)+w[j]*dt) end
        if paths[id] and (c[1]~=0 or c[2]~=0) then sim.addDrawingObjectItem(paths[id],{p[1],p[2],0.025,nextp[1],nextp[2],0.025}) end
    end
end
function sysCall_cleanup()
    if panel then ui.destroy(panel);panel=nil end
    for _,h in pairs(paths) do sim.removeDrawingObject(h) end
    paths={}
    commands={}
end
function sysCall_nonSimulation()
end
function sysCall_beforeSimulation()
    commands={}
    received=-100
end
