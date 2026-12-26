'use client'
import { useContext, useEffect, useRef, useState } from 'react'
import { ImagePlus, ImageMinus, Check, X } from 'lucide-react'
import { readBeeSheet, type BeeFace } from './beeFaces'
import { Modal } from './Feedback'
import { AccountNames } from './AccountNames'
import type { AccountState, Scope } from './model'

export function AccountPicture({ slot }: { slot: Scope }) {
  const account = useContext(AccountNames).find(a => a.id === slot)
  return account?.avatar ? <img className="account-picture" src={account.avatar} alt="" /> : <span className="account-initial" aria-hidden="true">{Array.from(account?.name || (slot === 'all' ? 'All' : slot))[0].toUpperCase()}</span>
}

export function PictureEditor({ account, refresh, close }: { account: AccountState; refresh: () => void; close:()=>void }) {
  const input = useRef<HTMLInputElement>(null)
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [choice,setChoice] = useState<BeeFace|null>(null)
  const [beeFaces,setFaces] = useState<BeeFace[]>([])
  const [loading,setLoading] = useState(true)
  useEffect(()=>{
    let active=true
    readBeeSheet().then(faces=>{if(active)setFaces(faces)})
      .catch(()=>{if(active)setError('Could not load bee faces.')})
      .finally(()=>{if(active)setLoading(false)})
    return ()=>{active=false}
  },[])
  const [remove,setRemove] = useState(false)

  function choose(face:typeof choice) {
    setChoice(face)
    setRemove(false)
    setError('')
  }
  async function upload(file:File) {
    setBusy(true)
    try {
      if (!['image/png','image/jpeg','image/webp'].includes(file.type) || file.size > 8*1024*1024)
        throw Error('Choose a PNG, JPEG or WebP under 8 MB.')
      const image=await createImageBitmap(file)
      const canvas=document.createElement('canvas')
      canvas.width=canvas.height=96
      const side=Math.min(image.width,image.height)
      canvas.getContext('2d')!.drawImage(image,(image.width-side)/2,(image.height-side)/2,side,side,0,0,96,96)
      image.close()
      choose({src:canvas.toDataURL(),name:'Custom picture'})
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not read picture.')
    } finally {setBusy(false)}
  }
  async function save() {
    setBusy(true)
    try {
      let body:Blob|undefined
      if (choice) {
        const image=new Image()
        image.src=choice.src
        await image.decode()
        const canvas=document.createElement('canvas')
        canvas.width=canvas.height=image.naturalWidth
        canvas.getContext('2d')!.drawImage(image,0,0)
        body=await new Promise<Blob>((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Could not prepare picture.')),'image/png'))
      } else if (!remove) return
      const result=await fetch('/api/accounts/'+account.id+'/picture',{method:'PUT',body})
      if (!result.ok) throw Error('Could not save picture.')
      refresh()
      close()
    } catch(e) {
      setError(e instanceof Error ? e.message : 'Could not save picture.')
    } finally {setBusy(false)}
  }
  return <Modal title="Profile picture" close={()=>{if(!busy)close()}}>
    <div className="bee-picker">
      <button className="bee-close" disabled={busy} aria-label="Close picture picker" onClick={close}><X size={18}/></button>
      <div className="bee-preview">
        {choice ? <img src={choice.src} alt={choice.name}/> : remove ? <span className="account-initial">{account.name.slice(0,1).toUpperCase()}</span> : <AccountPicture slot={account.id}/>}
        <div><strong>{account.name}</strong><small>{remove?'Picture removed':choice?'Preview':'Current picture'}</small></div>
        <input type="file" hidden ref={input} accept="image/jpeg,image/png,image/webp" onChange={e=>{
          const file=e.target.files?.[0]
          e.target.value=''
          if(file)void upload(file)
        }}/>
        <button disabled={busy} onClick={()=>input.current?.click()}><ImagePlus size={16}/>Upload image</button>
      </div>
      <h3>Bee faces {beeFaces.length>0 && <small>{beeFaces.length}</small>}</h3>
      {loading && <small>Loading…</small>}
      <div className="bee-grid">
        {beeFaces.map(face=><button key={face.name} aria-label={face.name} disabled={busy}
          aria-pressed={face===choice} onClick={()=>choose(face)}>
          <img src={face.src} alt=""/>
          {face===choice&&<Check size={14}/>}
        </button>)}
      </div>
      {error&&<p role="alert">{error}</p>}
    </div>
    <footer>
      {account.avatar&&<button className="bee-remove" disabled={busy||remove} onClick={()=>{choose(null);setRemove(true)}}><ImageMinus size={15}/>Remove</button>}
      <button disabled={busy} onClick={close}>Cancel</button>
      <button className="bee-save" disabled={busy||(!choice&&!remove)} onClick={save}>Save</button>
    </footer>
  </Modal>
}
