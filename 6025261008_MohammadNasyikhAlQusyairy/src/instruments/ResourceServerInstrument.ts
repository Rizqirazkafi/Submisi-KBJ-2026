import { createResourceServer } from '@/utils/server.ts';

export class ResourceServerInstrument {
  static create(options: any) { return createResourceServer(options); }
}
