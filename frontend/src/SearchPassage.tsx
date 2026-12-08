import {Button} from '../../packages/ui/src/primitives';
import type {SearchHighlightPart, SearchPassage} from '../../packages/contracts/src/contracts';

export function HighlightedText({parts}:{parts:SearchHighlightPart[]}) {
  return <>{parts.map((part,index)=>part.match?<mark key={index}>{part.text}</mark>:<span key={index}>{part.text}</span>)}</>;
}

export function SearchPassagePreview({name,passage,onOpen}:{name:string;passage:SearchPassage;onOpen?:()=>void}) {
  const parts=passage.excerpt_parts;
  return <div className="search-passage" onClick={event=>event.stopPropagation()}>
    <p className="result-summary">{parts?.length?<HighlightedText parts={parts}/>:passage.excerpt}</p>
    {!!passage.passage_parts?.some(part=>part.match)&&<details>
      <summary aria-label={`View matching passage for ${name}`}>View matching passage</summary>
      <p className="passage-label">Indexed text preview</p>
      <p className="passage-text"><HighlightedText parts={passage.passage_parts}/></p>
    </details>}
    {onOpen&&<Button onClick={onOpen} aria-label={`Open matching passage in ${name}`}>Open matching passage</Button>}
  </div>;
}
