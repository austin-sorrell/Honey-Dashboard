import beeSheet from '../public/bee-faces.png'

// Interior tile coordinates in the 910 × 908 reference, excluding grid lines.
// Four full rows followed by three rows with no seventh tile.
const columns = [9,138,266,395,524,653,782]
const rows = [8,137,266,395,524,653,782]
export type BeeFace = {name:string; src:string}

let gallery:Promise<BeeFace[]>|undefined

export function readBeeSheet() {
  return gallery ??= sliceSheet().catch(error=>{
    gallery=undefined
    throw error
  })
}

async function sliceSheet():Promise<BeeFace[]> {
  const sheet = new Image()
  sheet.src = beeSheet.src
  await sheet.decode()
  const tile = document.createElement('canvas')
  tile.width = tile.height = 120
  const ctx = tile.getContext('2d')!
  const faces:BeeFace[] = []
  for (const [row,y] of rows.entries()) {
    for (const x of columns.slice(0,row<4 ? 7 : 6)) {
      ctx.clearRect(0,0,tile.width,tile.height)
      ctx.drawImage(sheet,x,y,
        tile.width,tile.height,0,0,tile.width,tile.height)
      faces.push({name:'Bee '+(faces.length+1),src:tile.toDataURL('image/png')})
    }
  }
  return faces
}
