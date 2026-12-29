// Share the download across the navigation hint and the lazy Three.js scene.
let bytes: Promise<ArrayBuffer> | undefined
export function pcAsset() {
  return bytes ??= fetch('/models/pc.glb?assembly=3').then(response => {
    if (!response.ok) throw Error('PC model unavailable')
    return response.arrayBuffer()
  }).catch(error => { bytes = undefined; throw error })
}
