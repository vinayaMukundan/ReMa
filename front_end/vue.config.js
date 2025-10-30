const { defineConfig } = require('@vue/cli-service')
// module.exports = defineConfig({
//   transpileDependencies: true
// })

// vue.config.js (CLI) — Webpack under the hood
module.exports = {
  configureWebpack: {
    devtool: 'eval-cheap-module-source-map' // fast & mapped to .vue
  }
}
