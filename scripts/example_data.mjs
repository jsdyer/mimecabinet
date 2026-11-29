import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const root=resolve(process.argv[2]);
const read=path=>readFileSync(resolve(root,'web',path),'utf8');
const json=path=>JSON.parse(read(path));
const moduleFor=path=>import(pathToFileURL(resolve(root,'web',path)).href);
const model=await moduleFor('model.mjs');
const examples=json('worked-examples.json');
const app='mimecabinet';
const number=(value,digits=0)=>Number(value).toLocaleString('en-CA',{minimumFractionDigits:digits,maximumFractionDigits:digits});
for(const e of examples){
 if(app==='headerautopsy'){
  const {PAGE,REDIRECT}=await moduleFor('captures.mjs');
  if(e.kind==='comparison'){
   const r=model.compareHeaderSets(REDIRECT,PAGE);
   e.fields={paste:REDIRECT,candidate:PAGE};e.columns=['Header','Change','Redirect reading','Destination reading'];
   e.rows=r.headers.map(x=>[x.header,x.change,x.baselineReadings.join(' · ')||'Not observed',x.candidateReadings.join(' · ')||'Not observed']);
   e.summary=`The baseline reports HTTP ${r.baseline.status.join(', ')} and the destination reports HTTP ${r.candidate.status.join(', ')}. ${r.headers.filter(x=>x.change!=='Matching').length} header readings differ.`;
  }else{
   const r=model.parseHeaders(PAGE);e.fields={paste:PAGE};e.columns=['Header','Interpreted reading','Meaning'];e.rows=r.rows.map(x=>[x.header,x.reading,x.detail]);
   e.summary=`The captured response reports HTTP ${r.status.join(', ')} and contains ${r.rows.length} selected header fields.`;
  }
 }else if(app==='queryplan'){
  const before=model.parsePlan(JSON.stringify(model.examples.before)),after=model.parsePlan(JSON.stringify(model.examples.after)),r=model.comparePlans(before,after);
  e.fields={before:JSON.stringify(model.examples.before,null,2),after:JSON.stringify(model.examples.after,null,2)};
  e.columns=['Table','Access before → after','Index before → after','Estimated rows per scan'];
  e.rows=r.map(x=>[x.label,`${x.before.access} → ${x.after.access}`,`${x.before.key??'None chosen'} → ${x.after.key??'None chosen'}`,`${number(x.before.rows)} → ${number(x.after.rows)}`]);
  e.summary=`${r.length} table accesses are compared. The customers illustration changes from ${number(r[0].before.rows)} to ${number(r[0].after.rows)} estimated rows per scan.`;
 }else if(app==='composediff'){
  const config=model.validateConfig(json('config.json')),source=config.examples[Number(e.kind)];
  if(!source)throw Error('Unknown Compose example');
  const r=model.compareCompose(source.before,source.after,config,true);
  e.fields={before:source.before,after:source.after};e.columns=['Path or comparison','Change','Area'];
  e.rows=r.changes.map(x=>[x.path,x.kind,x.category]);if(!e.rows.length)e.rows=[['Environment list and map','No structural difference after matching by key','environment']];
  e.summary=`${r.changes.length} structural changes across ${r.services.length} ${r.services.length===1?'service':'services'}, with environment and label matching enabled.`;
 }else if(app==='mimecabinet'){
  const config=model.validateConfig(json('config.json')),index=model.makeIndex({...json('data/mime-db.json'),...config.customTypes});
  const matches=model.lookup(index,e.query),header=model.parseContentType(e.header);
  if(!matches.length)throw Error('Worked MIME example has no reference result');
  e.fields={query:e.query,'header-value':e.header};e.columns=['Media type','Known extensions','Reference provenance'];
  e.rows=matches.map(r=>[r.type,r.extensions.map(x=>'.'+x).join(', ')||'Not supplied',r.source]);
  if(e.slug==='json-content-type'){
   e.columns=['Part of the declaration','Parsed value'];
   e.rows=[['Media type',header.type],['Top-level type',header.topLevel],['Subtype',header.subtype],...header.parameters.map(p=>['Supplied '+p.name+' parameter',p.value])];
  }
  e.summary=`${e.query} matches ${matches.length} reference ${matches.length===1?'entry':'entries'}. The parsed declaration identifies ${header.type}.`;
 }else if(app==='magneticnorth'){
  const config=json('config.json'),place=config.presets.find(p=>p.id===e.place);if(!place)throw Error('Unknown model location');
  const modelData=model.parseCoefficients(read('data/WMM.COF'));
  const input={latitude:place.latitude,longitude:place.longitude,altitudeMetres:0,date:e.date},r=model.calculate(modelData,input);
  const degrees=value=>`${number(Math.abs(value),2)}° ${value<0?'west':'east'}`;
  e.fields={latitude:input.latitude,longitude:input.longitude,altitude:0,date:e.date,bearing:90};
  e.root_fields={latitude:input.latitude,longitude:input.longitude,altitude:0,bearing:90};
  e.columns=['Calculation input or output','Value'];
  e.rows=[['Latitude / longitude',`${input.latitude}, ${input.longitude}`],['Calculation date (UTC)',e.date],['WGS84 ellipsoid height','0 m'],['Modelled declination',degrees(r.declination)],['90° true bearing → magnetic',number(model.convertBearing(90,r.declination,'true'),2)+'°'],['Horizontal field',number(r.h)+' nT'],['Model compass zone',r.zone]];
  e.summary=`At the stated coordinates on ${e.date}, WMM2025 predicts ${degrees(r.declination)} declination. A 90° true bearing converts to ${number(model.convertBearing(90,r.declination,'true'),2)}° magnetic.`;
 }
}
process.stdout.write(JSON.stringify(examples));
