package observatory

import state "github.com/fatb4f/factory/contracts/state:state"

// The project composes directory-bound inspections and renders their results.
// Each public type delegates to its shared Factory contract.
#DirectoryBinding:     state.#DirectoryBinding
#IntrospectionBinding: state.#IntrospectionBinding
#InspectionProjection: state.#InspectionProjection
#InspectionRequest:    state.#InspectionRequest
#InspectionResult:     state.#InspectionResult
#InspectionViewResult: state.#InspectionViewResult
#RenderRequest:        state.#RenderRequest
#RenderProjection:     state.#RenderProjection
