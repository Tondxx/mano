import create from '../.local/node_modules/verovio/dist/verovio-module.mjs'
import { VerovioToolkit } from '../.local/node_modules/verovio/dist/verovio.mjs'
import { initWasm, Resvg } from '../.local/node_modules/@resvg/resvg-wasm/index.mjs'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'

const second = process.argv.includes('--second')
const output = second ? '.local/phase1/second/' : '.local/phase1/'
mkdirSync(output, {recursive:true})
const parts = second ? [
  ['F4+A4:2 G4+B4:2','A4 B4 C5 E5','D5:2 B4 G4','A4 G4 F4:2'],
  ['A2 C3 E3:2','F3:2 G3:2','C4 B3 A3 G3','F3:2 C3:2']
] : [
  ['E4 F4 G4 A4','B4 C5 D5:2','C5 A4 F4 A4','G4+B4:2 E4+G4:2'],
  ['C3:2 G3:2','F3 E3 D3 C3','A2:2 D3:2','G2 B2 C3:2']
]
const truth=[]
function voice(bar,staff) {
  let beat=0
  const body=bar.split(' ').map(item=>{
    const [names,d='1']=item.split(':')
    const notes=names.split('+').map((name,i)=>{
      truth.push([staff,beat,name,Number(d)])
      return `<note>${i?'<chord/>':''}<pitch><step>${name[0]}</step><octave>${name[1]}</octave></pitch><duration>${d}</duration><voice>${staff}</voice><type>${d==='1'?'quarter':'half'}</type><staff>${staff}</staff></note>`
    }).join('')
    beat+=Number(d)
    return notes
  }).join('')
  if(beat!==4) throw Error('Taktlänge')
  return body
}
const attrs='<attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>'
const bars=parts[0].map((r,i)=>{
  const index=truth.length
  const body=voice(r,1)+'<backup><duration>4</duration></backup>'+voice(parts[1][i],2)
  for(const n of truth.slice(index)) n[1]+=4*i
  return `<measure number="${i+1}">${i?'':attrs}${body}</measure>`
}).join('')
const xml=`<?xml version="1.0" encoding="UTF-8"?><score-partwise version="4.0"><part-list><score-part id="P1"><part-name> </part-name></score-part></part-list><part id="P1">${bars}</part></score-partwise>`
writeFileSync(output+'etude.musicxml',xml)
writeFileSync(output+'truth.json',JSON.stringify(truth))
const tk=new VerovioToolkit(await create())
tk.setOptions({pageWidth:1800,adjustPageHeight:true,breaks:'none',footer:'none',header:'none',scale:100})
if(!tk.loadData(xml)) throw Error('MusicXML')
const svg=tk.renderToSVG(1)
await initWasm(readFileSync('.local/node_modules/@resvg/resvg-wasm/index_bg.wasm'))
const png=new Resvg(svg,{fitTo:{mode:'width',value:2400},background:'white'}).render()
writeFileSync(output+'source.png',png.asPng())
console.log(png.width,png.height,truth.length)
if (process.argv.includes('--preview')) {
  const file=process.argv.includes('--engine')?'suggest':'reference'
  const hands=JSON.parse(readFileSync('.local/phase1/'+file+'.json','utf8')).slice(second?2:0)
  for(const mode of ['full','minimal']) {
    const digits=hands.map(h=>h[mode].flatMap(e=>e.fingers))
    let index=0
    const annotated=xml.replaceAll('</note>',()=>{
      const staff=truth[index++][0]
      const digit=digits[staff-1].shift()
      if(digit===undefined) throw Error('Zuordnung')
      if(!digit) return '</note>'
      const side=staff===1?'above':'below'
      return `<notations><technical><fingering placement="${side}">${digit}</fingering></technical></notations></note>`
    })
    if(!tk.loadData(annotated)) throw Error('Fingersatz')
    const graphic=tk.renderToSVG(1); writeFileSync(output+mode+'.svg',graphic)
    const image=new Resvg(graphic,{fitTo:{mode:'width',value:1600},font:{fontBuffers:[readFileSync('C:/Windows/Fonts/arialbd.ttf')],defaultFontFamily:'Arial'},background:'white'}).render()
    writeFileSync(output+mode+'.png',image.asPng())
    writeFileSync(output+mode+'.musicxml',annotated)
  }
}
