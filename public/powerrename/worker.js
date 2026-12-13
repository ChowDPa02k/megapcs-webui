// Adapter for the unmodified qBittorrent MultiRename engine (see COPYING).
// https://github.com/qbittorrent/qBittorrent/blob/master/src/webui/www/private/scripts/rename-files.js
self.window = self
self.qBittorrent = {
  Filesystem: {
    fileExtension(name) {
      const index = name.lastIndexOf('.')
      return index > 0 ? name.slice(index + 1) : ''
    }
  }
}
importScripts('rename-files.js')
self.onmessage = ({ data }) => {
  const engine = new self.qBittorrent.MultiRename.RenameFiles()
  Object.assign(engine, data.options)
  engine.selectedFiles = data.paths.map(path => ({ path, original: path.split('/').pop() }))
  engine.onInvalidRegex = () => { throw new Error('Invalid regex') }
  engine.setReplacement(data.replacement)
  engine.setSearch(data.search)
  self.postMessage(Object.fromEntries(engine.selectedFiles.map(row => [row.path, row.renamed ?? row.original])))
}
