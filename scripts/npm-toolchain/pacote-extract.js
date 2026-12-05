  async #extract (dest, tarball) {
    // tar 8 accepts Minipass as an async iterable and resolves after extraction.
    await tar.x({ ...this.#tarxOptions({ cwd: dest }), input: tarball })
    return {
      resolved: this.resolved,
      integrity: this.integrity && String(this.integrity),
      from: this.from,
    }
  }
